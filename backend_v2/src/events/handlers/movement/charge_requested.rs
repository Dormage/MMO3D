use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::combat::core::travel;
use crate::game::models::movement::MovementOwner;
use crate::game::services::travel as step;
use crate::sim::state::Sim;

use super::support;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    action_id: u64,
    key: String,
    target: i64,
    range: f64,
) -> Result<Vec<Event>> {
    if support::current(sim, id, action_id, &key).is_none()
        || !super::dash_requested::alive(sim, id)
    {
        return Ok(Vec::new());
    }
    let Some(state) = travel::position_state(&sim.combat, &sim.world, id) else {
        return Ok(Vec::new());
    };
    let Some(target_position) = sim
        .combat
        .actor(target)
        .and_then(|actor| crate::game::combat::monsters::live_position(&sim.world, actor))
    else {
        return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
    };
    let range_mm = (range * 1000.0).round() as i32;
    if step::tiles_in_range(
        state.position.horizontal().tile_position(),
        target_position.horizontal().tile_position(),
        range_mm,
    ) {
        return Ok(vec![support::arrival(
            id,
            action_id,
            &key,
            Some(state.position),
            Some(target),
            range,
            "Charge blocked",
            sim.tick,
        )]);
    }
    let (start_cell, destination) = {
        let Some(region) = state.region.as_deref() else {
            return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
        };
        let Some(map) = sim.world.map(region) else {
            return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
        };
        let Some(start_cell) = step::position_cell(map, state.position) else {
            return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
        };
        let Some(destination) =
            step::approach_destination(map, state.position, target_position, range_mm)
        else {
            return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
        };
        (start_cell, destination)
    };
    if step::tile_key(destination) == step::tile_key(state.position) {
        return Ok(vec![support::arrival(
            id,
            action_id,
            &key,
            Some(state.position),
            Some(target),
            range,
            "Charge blocked",
            sim.tick,
        )]);
    }
    let Some(region) = state.region.as_deref() else {
        return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
    };
    let budget = {
        let Some(map) = sim.world.map(region) else {
            return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
        };
        let Some(destination_cell) = positive(map.surface(destination, 0)) else {
            return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
        };
        step::route_budget(map, start_cell, destination_cell)
    };
    let Some(path) = sim
        .world
        .forced_route(region, state.position, destination, budget)
    else {
        return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
    };
    if !sim
        .world
        .start_forced_path(id, &path, sim.tick as i64)
    {
        return Ok(support::cancel(sim, id, action_id, "Charge blocked"));
    }
    let ticks = step::arrival_ticks(
        step::path_distance(state.position, &path),
        travel::charge_budget_per_tick(),
    );
    let arrival = sim.tick + ticks;
    support::set_end_tick(sim, id, action_id, arrival);
    super::dash_requested::sync_actor(sim, id);
    Ok(vec![
        Event::Movement(MovementEvent::MoveStarted {
            id,
            owner: MovementOwner::Forced,
        }),
        support::arrival(
            id,
            action_id,
            &key,
            Some(destination),
            Some(target),
            range,
            "Charge blocked",
            arrival,
        ),
    ])
}

fn positive(cell: i32) -> Option<i32> {
    (cell >= 0).then_some(cell)
}
