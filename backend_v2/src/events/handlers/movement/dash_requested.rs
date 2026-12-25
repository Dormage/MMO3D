use anyhow::Result;

use crate::events::{CombatEvent, Event, MovementEvent};
use crate::game::combat::core::travel;
use crate::game::models::movement::MovementOwner;
use crate::game::services::travel as step;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, tiles: i32) -> Result<Vec<Event>> {
    if tiles <= 0 || !alive(sim, id) {
        return Ok(Vec::new());
    }
    let Some(state) = travel::position_state(&sim.combat, &sim.world, id) else {
        return Ok(Vec::new());
    };
    let direction = state.last_direction;
    if direction == (0, 0) {
        return Ok(Vec::new());
    }
    let path = {
        let Some(region) = state.region.as_deref() else {
            return Ok(Vec::new());
        };
        let Some(map) = sim.world.map(region) else {
            return Ok(Vec::new());
        };
        let occupied = travel::occupied_tiles(&sim.combat, &sim.world, id, None);
        step::step_points(map, state.position, direction, tiles, |point| {
            occupied.contains(&step::tile_key(*point))
        })
    };
    if path.is_empty() || !sim.world.start_forced_path(id, &path, sim.tick as i64) {
        return Ok(Vec::new());
    }
    sync_actor(sim, id);
    Ok(vec![
        Event::Movement(MovementEvent::MoveStarted {
            id,
            owner: MovementOwner::Forced,
        }),
        Event::Combat(CombatEvent::ActorMoved { actor: id }),
    ])
}

pub(super) fn alive(sim: &Sim, id: i64) -> bool {
    sim.combat
        .actor(id)
        .is_some_and(|actor| !actor.dead && actor.hp > 0)
}

pub(super) fn sync_actor(sim: &mut Sim, id: i64) {
    if let Some(snapshot) = sim.world.snapshot(id)
        && let Some(actor) = sim.combat.actor_mut(id)
    {
        actor.point = Some(snapshot.position);
        actor.region = Some(snapshot.region);
    }
}
