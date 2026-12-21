//! Session retirement and position persistence used by event handlers.

use std::collections::HashMap;

use crate::game::combat::state::hero as bridge;
use crate::game::models::session::Session;
use crate::sim::state::Sim;

type StorePoint = crate::storage::store::Point;
type StoreLocation = crate::storage::store::Location;

/// Save the current world position for these characters in one transaction.
pub(crate) fn save_positions(sim: &mut Sim, sessions: impl IntoIterator<Item = i64>) {
    let ids: Vec<i64> = sessions.into_iter().collect();
    let mut locations = HashMap::new();
    for id in &ids {
        let Some(location) = sim.world.location(*id) else {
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
        if let Some(actor) = sim.combat.actor(*id).cloned()
            && let Some(hero) = sim.heroes.get_mut(id)
        {
            bridge::sync_to_hero(
                hero,
                &actor,
                &sim.combat,
                &sim.catalogs.items,
                sim.tick,
            );
        }
        if let Some(hero) = sim.heroes.get(id) {
            combat.insert(*id, hero.save(sim.tick as i64));
        }
    }
    if let Err(error) = sim.store.save(&locations, &combat) {
        eprintln!("[session] saving player positions: {error:#}");
    }
}

/// Leave the world. Java `retire` saves the hero, cleans social and battle
/// state, and despawns movement. Social and battle cleanup arrive with those
/// ports.
pub(crate) fn retire(sim: &mut Sim, session: &Session) {
    save_positions(sim, [session.character_id]);
    crate::game::services::battle::leave_battle(sim, &session.region, session.character_id);
    sim.world.despawn(session.character_id);
    sim.inventories.remove(&session.character_id);
    sim.quests.remove(&session.character_id);
    sim.heroes.shift_remove(&session.character_id);
}
