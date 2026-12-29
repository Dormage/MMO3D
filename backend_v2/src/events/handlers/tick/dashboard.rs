//! Publishes the dashboard's live player and monster rows on demand.
//!
//! The admin dashboard polls live routes every three seconds while it is
//! open. A short read lease keeps the 200 ms publish cadence during that
//! window and stops the work when the dashboard closes. The simulation thread
//! copies the needed fields into owned inputs; the dashboard worker builds the
//! JSON so serialization never runs in the game loop.

use serde_json::Map;

use crate::content::regions;
use crate::game::models::nav::Point;
use crate::game::models::session::Session;
use crate::sim::dashboard::{
    DashboardInput, MonsterInput, NpcInput, PlayerDetail, PlayerInput, RegionInput,
};
use crate::sim::state::Sim;

pub(crate) fn publish(sim: &Sim, tick: u64) {
    let requested = sim.live.take_refresh_request();
    let periodic = tick.is_multiple_of(20) && sim.live.dashboard_active(sim.now_ms);
    if !requested && !periodic {
        return;
    }

    let watched = sim.live.watched_character(sim.now_ms);
    let mut players = Vec::with_capacity(sim.sessions.len());
    for session in sim.sessions.values() {
        let Some(snapshot) = sim.world.snapshot(session.character_id) else {
            continue;
        };
        let Point { x, y, height } = snapshot.position;
        let inventory = sim.inventories.get(&session.character_id);
        let hero = sim.heroes.get(&session.character_id);
        let (hp, max_hp) = match sim.combat.actor(session.character_id) {
            Some(actor) => (actor.hp, actor.max_hp()),
            None => match hero {
                Some(hero) => (hero.unit.hp, hero.unit.max),
                None => (0, 0),
            },
        };
        let (gold, bank_gold) = inventory
            .map(|inventory| (inventory.bag.gold, inventory.bag.bank_gold))
            .unwrap_or((0, 0));
        let detail = if watched == Some(session.character_id) {
            inventory.map(|inventory| PlayerDetail {
                bag: inventory.bag.clone(),
                stats: hero.map(|hero| hero.stats.clone()).unwrap_or_default(),
            })
        } else {
            None
        };
        let mut network = Map::new();
        if session.expires == 0 {
            sim.registry.sample_network(session.conn, &mut network);
        }
        players.push(PlayerInput {
            character_id: session.character_id,
            account_id: session.account_id,
            username: session.username.clone(),
            name: session.character_name.clone(),
            region: session.region.clone(),
            x: f64::from(x) / 1000.0,
            z: f64::from(y) / 1000.0,
            height: f64::from(height) / 1000.0,
            moving: snapshot.moving,
            doing: doing(sim, session, snapshot.moving),
            network,
            movement_owner: snapshot.owner.name(),
            connection_state: if session.transferring {
                "travelling"
            } else {
                "in world"
            },
            gold,
            bank_gold,
            hp,
            max_hp,
            detail,
        });
    }

    let mut monsters = Vec::new();
    for actor in sim.combat.actors.values() {
        if !actor.is_monster() || actor.dead {
            continue;
        }
        let Some(point) = actor.point else {
            continue;
        };
        let Some(region) = actor.region.as_deref() else {
            continue;
        };
        monsters.push(MonsterInput {
            region: region.to_string(),
            entity_id: actor.id,
            species: actor.species().unwrap_or("").to_string(),
            x: f64::from(point.x) / 1000.0,
            z: f64::from(point.y) / 1000.0,
            height: f64::from(point.height) / 1000.0,
            target: actor.target.unwrap_or(0),
        });
    }

    let regions = sim
        .monsters
        .regions()
        .into_iter()
        .map(|region| {
            let nodes = sim
                .gathering
                .snapshot(&region)
                .into_iter()
                .filter(|node| node.hp > 0)
                .collect();
            RegionInput { region, nodes }
        })
        .collect();

    let mut npcs = Vec::new();
    for region in regions::ALL {
        let Some(layout) = sim.world.npcs(region) else {
            continue;
        };
        for row in layout.rows() {
            if layout.actor(row.id).is_none() {
                continue;
            }
            npcs.push(NpcInput {
                region,
                id: row.id,
                label: layout.label(row.id),
            });
        }
    }

    let input = DashboardInput {
        tick,
        players,
        monsters,
        regions,
        npcs,
    };
    if let Some(input) = sim.live.queue_dashboard(input) {
        let rows = input.build();
        sim.live.publish(
            tick,
            rows.players,
            rows.monsters,
            rows.characters,
            rows.npcs,
            rows.editor_live,
        );
    }
}

/// What a player is busy with, in plain words.
fn doing(sim: &Sim, session: &Session, moving: bool) -> String {
    let id = session.character_id;
    if session.expires != 0 {
        return "lost the connection".to_string();
    }
    if session.transferring {
        return "travelling".to_string();
    }
    let actor = sim.combat.actor(id);
    if actor.is_some_and(|actor| actor.dead) {
        return "dead".to_string();
    }
    if session.viewing {
        return "watching the arena".to_string();
    }
    if let Some(actor) = actor
        && actor.engaged_until > sim.tick
    {
        let opponent = actor.target.and_then(|target| sim.combat.actor(target));
        return match opponent {
            Some(opponent) => format!("fighting {}", opponent.name),
            None => "in combat".to_string(),
        };
    }
    if session.in_arena() {
        return "in the arena".to_string();
    }
    let node = sim
        .gathering
        .snapshot(&session.region)
        .into_iter()
        .find(|node| node.worker == id && node.hp > 0);
    match node {
        Some(node) if node.kind == "wood" => "felling a tree",
        Some(_) => "mining a rock",
        None if moving => "walking",
        None => "standing",
    }
    .to_string()
}
