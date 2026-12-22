//! Session retirement and position persistence used by event handlers.

use std::collections::HashMap;

use crate::game::combat::state::hero as bridge;
use crate::game::models::movement::Location;
use crate::game::models::session::Session;
use crate::game::services::gathering;
use crate::ids::ConnId;
use crate::sim::state::Sim;

type StorePoint = crate::storage::store::Point;
type StoreLocation = crate::storage::store::Location;

/// Save the current world position for these characters in one transaction.
pub(crate) fn save_positions(sim: &mut Sim, sessions: impl IntoIterator<Item = i64>) {
    let ids: Vec<i64> = sessions.into_iter().collect();
    let arena_home: HashMap<i64, Option<Location>> = sim
        .sessions
        .values()
        .filter(|session| session.match_id.is_some())
        .map(|session| (session.character_id, session.home))
        .collect();
    let mut locations = HashMap::new();
    for id in &ids {
        let location = match arena_home.get(id) {
            Some(Some(home)) => Some(*home),
            _ => sim.world.location(*id),
        };
        let Some(location) = location else {
            continue;
        };
        locations.insert(
            *id,
            StoreLocation {
                start: StorePoint {
                    x: location.start.x,
                    y: location.start.y,
                    height: location.start.height,
                },
                end: StorePoint {
                    x: location.end.x,
                    y: location.end.y,
                    height: location.end.height,
                },
                progress: location.progress,
            },
        );
    }
    let mut combat = HashMap::new();
    for id in &ids {
        if !arena_home.contains_key(id)
            && let Some(actor) = sim.combat.actor(*id).cloned()
            && let Some(hero) = sim.heroes.get_mut(id)
        {
            bridge::sync_to_hero(hero, &actor, &sim.combat, &sim.catalogs.items, sim.tick);
        }
        if let Some(hero) = sim.heroes.get(id) {
            combat.insert(*id, hero.save(sim.tick as i64));
        }
    }
    if let Err(error) = sim.store.save(&locations, &combat) {
        eprintln!("[session] saving player positions: {error:#}");
    }
}

/// Leave the world. Java `retire` clears social state, saves the hero, leaves
/// the legacy battle, and despawns movement.
pub(crate) fn retire(sim: &mut Sim, session: &mut Session) {
    crate::game::services::social::retire(sim, session.character_id);
    crate::game::services::arena::retire(sim, session);
    save_positions(sim, [session.character_id]);
    gathering::release_work(sim, session.character_id);
    crate::game::services::battle::leave_battle(sim, &session.region, session.character_id);
    sim.world.despawn(session.character_id);
    sim.inventories.remove(&session.character_id);
    sim.quests.remove(&session.character_id);
    sim.heroes.shift_remove(&session.character_id);
}

/// Retire every session whose reconnect grace deadline has passed. The tick
/// listener passes Java's one-based `onTick` value.
pub(crate) fn retire_expired(sim: &mut Sim, tick: u64) -> Vec<i64> {
    let expired: Vec<ConnId> = sim
        .sessions
        .iter()
        .filter(|(_, session)| session.expires != 0 && tick >= session.expires)
        .map(|(key, _)| *key)
        .collect();
    let mut retired = Vec::new();
    for key in expired {
        if let Some(mut session) = sim.sessions.shift_remove(&key) {
            retire(sim, &mut session);
            retired.push(session.character_id);
        }
    }
    retired
}
