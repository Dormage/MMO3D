use anyhow::Result;

use crate::events::{CombatEvent, Event, MovementEvent, SessionEvent};
use crate::game::models::combat::Hero as CombatHero;
use crate::game::models::movement::Location;
use crate::game::models::nav::Point;
use crate::game::models::session::Session;
use crate::game::services::inventory as inventory_service;
use crate::game::services::quest as quest_service;
use crate::game::services::world::WorldResult;
use crate::ids::ConnId;
use crate::sim::state::{ConnectionState, Sim};

use super::common;

/// Players and bots in the world at the same time.
pub(super) const MAX_PLAYERS: usize = 512;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    character_id: i64,
) -> Result<Vec<Event>> {
    if common::ignore_transferring(sim, conn) {
        return Ok(Vec::new());
    }
    let (account_id, username) = match sim.connections.get(&conn) {
        Some(info)
            if info.state == ConnectionState::Authenticated
                && !sim.sessions.contains_key(&conn) =>
        {
            (info.account_id, info.username.clone())
        }
        _ => {
            sim.disconnect(conn);
            return Ok(Vec::new());
        }
    };
    let now = sim.tick;
    if sim
        .denied_entry
        .get(&conn)
        .is_some_and(|denied| now.saturating_sub(*denied) < 25)
    {
        sim.disconnect(conn);
        return Ok(Vec::new());
    }
    if sim.sessions.len() >= MAX_PLAYERS {
        deny_error(
            sim,
            conn,
            sequence,
            account_id,
            "Server full. Try again shortly.",
        );
        return Ok(Vec::new());
    }
    let heroes = match sim.store.list(account_id) {
        Ok(heroes) => heroes,
        Err(error) => {
            eprintln!("[session] listing account {account_id}: {error:#}");
            sim.disconnect(conn);
            return Ok(Vec::new());
        }
    };
    let Some(hero) = heroes.into_iter().find(|hero| hero.id == character_id) else {
        deny_error(
            sim,
            conn,
            sequence,
            account_id,
            "Character unavailable or already online.",
        );
        return Ok(Vec::new());
    };
    if sim.dirty_locations.contains_key(&hero.id) || sim.dirty_combat.contains_key(&hero.id) {
        deny_error(
            sim,
            conn,
            sequence,
            account_id,
            "Character unavailable or already online.",
        );
        return Ok(Vec::new());
    }
    let location = hero.location.map(|location| Location {
        start: Point {
            x: location.start.x,
            y: location.start.y,
            height: location.start.height,
        },
        end: Point {
            x: location.end.x,
            y: location.end.y,
            height: location.end.height,
        },
        progress: location.progress,
    });
    if sim.world.restore(hero.id, &hero.region, location) != WorldResult::Spawned {
        deny_error(
            sim,
            conn,
            sequence,
            account_id,
            "Character unavailable or already online.",
        );
        return Ok(Vec::new());
    }
    if let Err(message) = (|| -> Result<(), String> {
        inventory_service::load(sim, hero.id)?;
        quest_service::load(sim, hero.id)?;
        inventory_service::expire(sim, hero.id)?;
        Ok(())
    })() {
        eprintln!("[session] loading character {}: {message}", hero.id);
        sim.world.despawn(hero.id);
        sim.inventories.remove(&hero.id);
        sim.quests.remove(&hero.id);
        deny_error(sim, conn, sequence, account_id, "Could not load inventory.");
        return Ok(Vec::new());
    }
    let saved = match sim.store.combat(hero.id) {
        Ok(saved) => saved,
        Err(error) => {
            eprintln!(
                "[session] loading combat for character {}: {error:#}",
                hero.id
            );
            sim.world.despawn(hero.id);
            sim.inventories.remove(&hero.id);
            sim.quests.remove(&hero.id);
            deny_error(sim, conn, sequence, account_id, "Could not load inventory.");
            return Ok(Vec::new());
        }
    };
    let Some(inventory) = sim.inventories.get(&hero.id) else {
        sim.world.despawn(hero.id);
        sim.quests.remove(&hero.id);
        deny_error(sim, conn, sequence, account_id, "Could not load inventory.");
        return Ok(Vec::new());
    };
    let mut combat_hero = CombatHero::new(hero.id, inventory, &sim.catalogs.items);
    combat_hero.name = hero.name.clone();
    if let Err(message) = combat_hero.restore(saved.as_deref(), sim.tick as i64) {
        eprintln!(
            "[session] loading combat for character {}: {message}",
            hero.id
        );
        sim.world.despawn(hero.id);
        sim.inventories.remove(&hero.id);
        sim.quests.remove(&hero.id);
        deny_error(sim, conn, sequence, account_id, "Could not load inventory.");
        return Ok(Vec::new());
    }
    sim.heroes.insert(hero.id, combat_hero);
    let mut session = Session::new(
        conn,
        account_id,
        username,
        hero.id,
        hero.name.clone(),
        hero.region.clone(),
        hero.look,
    );
    session.ack = sequence;
    session.saved_combat = saved;
    sim.denied_entry.remove(&conn);
    sim.sessions.insert(conn, session);
    if let Some(info) = sim.connections.get_mut(&conn) {
        info.character_name = hero.name.clone();
        info.state = ConnectionState::InWorld;
    }
    let Some(session) = sim.sessions.get(&conn).cloned() else {
        return Ok(Vec::new());
    };
    if let Err(error) = common::zone(sim, &session) {
        eprintln!("[session] zone for character {}: {error:#}", hero.id);
        sim.sessions.shift_remove(&conn);
        sim.heroes.shift_remove(&hero.id);
        sim.world.despawn(hero.id);
        sim.inventories.remove(&hero.id);
        sim.quests.remove(&hero.id);
        sim.disconnect(conn);
        return Ok(Vec::new());
    }
    let mut queued = crate::events::handlers::dispatch_immediate(
        sim,
        Event::Movement(MovementEvent::Spawned {
            id: hero.id,
            region: hero.region.clone(),
        }),
        |child| matches!(child, Event::Combat(CombatEvent::ActorMoved { .. })),
    );
    queued.extend(crate::events::handlers::dispatch_immediate(
        sim,
        Event::Session(SessionEvent::Entered {
            conn,
            id: hero.id,
            region: hero.region.clone(),
        }),
        |child| {
            matches!(
                child,
                Event::Combat(CombatEvent::HeroSync { .. })
                    | Event::Movement(MovementEvent::SpeedChanged { .. })
            )
        },
    ));
    Ok(queued)
}

fn deny_error(sim: &mut Sim, conn: ConnId, sequence: u16, account_id: i64, message: &str) {
    let now = sim.tick;
    sim.denied_entry.insert(conn, now);
    if let Err(error) = common::roster(sim, conn, sequence, account_id, message) {
        eprintln!("[session] roster for account {account_id}: {error:#}");
        sim.disconnect(conn);
    }
}
