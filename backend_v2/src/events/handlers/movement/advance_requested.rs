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
    target: Option<i64>,
    tiles: i32,
) -> Result<Vec<Event>> {
    if support::current(sim, id, action_id, &key).is_none()
        || !super::dash_requested::alive(sim, id)
    {
        return Ok(Vec::new());
    }
    let Some(state) = travel::position_state(&sim.combat, &sim.world, id) else {
        return Ok(Vec::new());
    };
    sim.world.stop_any(id, sim.tick as i64);
    let target_position = target.and_then(|target_id| {
        sim.combat
            .actor(target_id)
            .and_then(|actor| crate::game::combat::monsters::live_position(&sim.world, actor))
    });
    let target_direction = target_position
        .map(|point| step::tile_direction(state.position, point))
        .unwrap_or((0, 0));
    let direction = if target_direction == (0, 0) {
        state.last_direction
    } else {
        target_direction
    };
    if direction == (0, 0) || tiles <= 0 {
        return Ok(vec![support::arrival(
            id,
            action_id,
            &key,
            None,
            None,
            0.0,
            "Advance blocked",
            sim.tick,
        )]);
    }
    let (start_cell, start_point, destination) = {
        let Some(region) = state.region.as_deref() else {
            return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
        };
        let Some(map) = sim.world.map(region) else {
            return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
        };
        let Some(start_cell) = step::position_cell(map, state.position) else {
            return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
        };
        let start_point = map.point(start_cell);
        let occupied = travel::occupied_tiles(&sim.combat, &sim.world, id, target);
        let target_tile = target_position.map(step::tile_key);
        let path = step::step_points(map, state.position, direction, tiles, |point| {
            occupied.contains(&step::tile_key(*point))
                || target_tile == Some(step::tile_key(*point))
        });
        let destination = path.last().copied().unwrap_or(start_point);
        (start_cell, start_point, destination)
    };
    if destination == start_point
        || step::tile_key(destination) == step::tile_key(state.position)
    {
        return Ok(vec![support::arrival(
            id,
            action_id,
            &key,
            None,
            None,
            0.0,
            "Advance blocked",
            sim.tick,
        )]);
    }
    let Some(region) = state.region.as_deref() else {
        return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
    };
    let budget = {
        let Some(map) = sim.world.map(region) else {
            return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
        };
        let Some(destination_cell) = positive(map.surface(destination, 0)) else {
            return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
        };
        step::route_budget(map, start_cell, destination_cell)
    };
    let Some(path) = sim
        .world
        .forced_route(region, state.position, destination, budget)
    else {
        return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
    };
    if !sim
        .world
        .start_forced_path(id, &path, sim.tick as i64)
    {
        return Ok(support::cancel(sim, id, action_id, "Advance blocked"));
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
            None,
            None,
            0.0,
            "Advance blocked",
            arrival,
        ),
    ])
}

fn positive(cell: i32) -> Option<i32> {
    (cell >= 0).then_some(cell)
}
