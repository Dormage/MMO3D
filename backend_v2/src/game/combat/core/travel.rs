//! Occupancy and charge timing for forced movement.

use std::collections::HashSet;

use crate::game::combat::monsters::live_position;
use crate::game::combat::state::world::CombatWorld;
use crate::game::models::movement::{FORCED_SPEED_MULTIPLIER, SERVER_TPS};
use crate::game::models::nav::Point;
use crate::game::models::position::TILE_SCALE;
use crate::game::services::world::{PLAYER_SPEED, World};
use crate::game::services::travel::tile_key;

/// Current movement state for either a hero in `World` or a combat-only actor
/// used by tests and short-lived encounters.
pub struct PositionState {
    pub position: Point,
    pub region: Option<String>,
    pub last_direction: (i32, i32),
    pub moving: bool,
}

pub fn position_state(
    combat: &CombatWorld,
    navigation: &World,
    actor: i64,
) -> Option<PositionState> {
    if let Some(snapshot) = navigation.snapshot(actor) {
        return Some(PositionState {
            position: snapshot.position,
            region: Some(snapshot.region),
            last_direction: snapshot.last_direction,
            moving: snapshot.moving,
        });
    }
    let actor = combat.actor(actor)?;
    let movement = actor.movement.as_ref();
    let position = movement
        .map(|movement| movement.position())
        .or(actor.point)?;
    Some(PositionState {
        position,
        region: actor.region.clone(),
        last_direction: movement.map(|movement| movement.last_direction()).unwrap_or((0, 0)),
        moving: movement.is_some_and(|movement| movement.is_moving()),
    })
}

/// Living actors block their current 1m tile. The mover is always excluded;
/// callers can also exclude a skill target, matching Java `canDashInto`.
pub fn occupied_tiles(
    combat: &CombatWorld,
    navigation: &World,
    actor: i64,
    excluded: Option<i64>,
) -> HashSet<(i32, i32)> {
    let Some(mover) = combat.actor(actor) else {
        return HashSet::new();
    };
    let region = mover.region.clone();
    let arena = mover.arena_match;
    let mut tiles = HashSet::new();
    for other in combat.actors.values() {
        if other.id == actor || Some(other.id) == excluded {
            continue;
        }
        if other.dead || other.hp <= 0 {
            continue;
        }
        if other.region != region || other.arena_match != arena {
            continue;
        }
        let Some(point) = live_position(navigation, other) else {
            continue;
        };
        tiles.insert(tile_key(point));
    }
    tiles
}

pub fn charge_budget_per_tick() -> i32 {
    (PLAYER_SPEED * TILE_SCALE * FORCED_SPEED_MULTIPLIER) / SERVER_TPS
}
