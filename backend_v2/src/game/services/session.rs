//! Session retirement and position persistence used by event handlers.

use std::collections::HashMap;

use crate::game::combat::state::hero as bridge;
use crate::game::models::movement::Location;
use crate::game::models::session::Session;
use crate::game::services::gathering;
use crate::ids::ConnId;
use crate::sim::state::Sim;

type StoreLocation = crate::storage::store::Location;

#[derive(Clone)]
struct SaveEntry {
    id: i64,
    arena: bool,
    home: Option<Location>,
    saved_location: Option<StoreLocation>,
    saved_combat: Option<String>,
}

/// Compute the dirty maps for these sessions and write them. Entries that
/// were already dirty from a failed checkpoint stay in the maps until a write
/// succeeds, matching Java `MovementDispatcher.save`.
fn save_entries(
    sim: &mut Sim,
    entries: Vec<SaveEntry>,
) -> Option<(HashMap<i64, StoreLocation>, HashMap<i64, String>)> {
    for entry in entries {
        if !entry.arena
            && let Some(actor) = sim.combat.actor(entry.id).cloned()
            && let Some(hero) = sim.heroes.get_mut(&entry.id)
        {
            bridge::sync_to_hero(hero, &actor, &sim.combat, &sim.catalogs.items, sim.tick);
        }
        let location = entry
            .home
            .or_else(|| sim.world.location(entry.id))
            .map(StoreLocation::from);
        if let Some(location) = location
            && entry.saved_location != Some(location.clone())
        {
            sim.dirty_locations.insert(entry.id, location);
        }
        if let Some(hero) = sim.heroes.get(&entry.id) {
            let state = hero.save(sim.tick as i64);
            if entry.saved_combat.as_deref() != Some(state.as_str()) {
                sim.dirty_combat.insert(entry.id, state);
            }
        }
    }
    if let Err(error) = sim.store.save(&sim.dirty_locations, &sim.dirty_combat) {
        eprintln!("[session] saving player positions: {error:#}");
        return None;
    }
    Some((
        std::mem::take(&mut sim.dirty_locations),
        std::mem::take(&mut sim.dirty_combat),
    ))
}

/// Save the current world position for these characters in one transaction.
pub(crate) fn save_positions(sim: &mut Sim, sessions: impl IntoIterator<Item = i64>) {
    let entries: Vec<SaveEntry> = sessions
        .into_iter()
        .filter_map(|id| {
            let session = sim.session_for_character(id)?;
            Some(SaveEntry {
                id,
                arena: session.match_id.is_some(),
                home: session.home,
                saved_location: session.saved.clone(),
                saved_combat: session.saved_combat.clone(),
            })
        })
        .collect();
    let Some((locations, combat)) = save_entries(sim, entries) else {
        return;
    };
    for session in sim.sessions.values_mut() {
        if let Some(location) = locations.get(&session.character_id) {
            session.saved = Some(location.clone());
        }
        if let Some(state) = combat.get(&session.character_id) {
            session.saved_combat = Some(state.clone());
        }
    }
}

/// Save one session that has already been removed from the session map.
fn save_detached(sim: &mut Sim, session: &mut Session) {
    let entry = SaveEntry {
        id: session.character_id,
        arena: session.match_id.is_some(),
        home: session.home,
        saved_location: session.saved.clone(),
        saved_combat: session.saved_combat.clone(),
    };
    let Some((locations, combat)) = save_entries(sim, vec![entry]) else {
        return;
    };
    if let Some(location) = locations.get(&session.character_id) {
        session.saved = Some(location.clone());
    }
    if let Some(state) = combat.get(&session.character_id) {
        session.saved_combat = Some(state.clone());
    }
}

/// Leave the world. Java `retire` clears social state, saves the hero, leaves
/// the legacy battle, and despawns movement.
pub(crate) fn retire(sim: &mut Sim, session: &mut Session) {
    crate::game::services::social::retire(sim, session.character_id);
    crate::game::services::arena::retire(sim, session);
    save_detached(sim, session);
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
