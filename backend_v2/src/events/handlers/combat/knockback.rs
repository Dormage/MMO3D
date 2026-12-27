//! Push a unit away from a tile, matching Java `KnockbackEntityEvent`.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event, MovementEvent};
use crate::game::combat::core::travel;
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::game::services::travel as step;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    origin: Point,
    tiles: i32,
) -> Result<Vec<Event>> {
    if tiles <= 0 {
        return Ok(Vec::new());
    }
    let Some(target) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if target.dead || target.hp <= 0 {
        return Ok(Vec::new());
    }
    let is_monster = target.is_monster();
    let Some(state) = travel::position_state(&sim.combat, &sim.world, actor) else {
        return Ok(Vec::new());
    };
    let Some(region) = state.region.as_deref() else {
        return Ok(Vec::new());
    };
    let current = state.position;
    let direction = step::tile_direction(origin, current);
    if direction == (0, 0) {
        return Ok(Vec::new());
    }
    let path = {
        let Some(map) = sim.world.map(region) else {
            return Ok(Vec::new());
        };
        let occupied = travel::occupied_tiles(&sim.combat, &sim.world, actor, Some(actor));
        step::step_points(map, current, direction, tiles, |point| {
            occupied.contains(&step::tile_key(*point))
                || (is_monster && sim.world.in_safe_zone(region, *point))
        })
    };
    if path.is_empty() {
        return Ok(Vec::new());
    }

    let moved = if is_monster {
        let Some(movement) = sim
            .combat
            .actor_mut(actor)
            .and_then(|target| target.movement.as_mut())
        else {
            return Ok(Vec::new());
        };
        movement.stop_moving(sim.tick as i64);
        movement.start_moving_fresh(MovementOwner::Forced, &path, sim.tick as i64);
        true
    } else {
        sim.world.stop_any(actor, sim.tick as i64);
        sim.world
            .start_forced_path(actor, &path, sim.tick as i64)
    };
    if !moved {
        return Ok(Vec::new());
    }

    if is_monster {
        let mut events = vec![scheduled(
            sim,
            CombatEvent::MonsterMoveDue { actor },
            1,
        )];
        events.push(super::monster_decide_due::wake(sim, actor, 30));
        return Ok(events);
    }

    Ok(vec![
        Event::Movement(MovementEvent::MoveStarted {
            id: actor,
            owner: MovementOwner::Forced,
        }),
        Event::Combat(CombatEvent::ActorMoved { actor }),
    ])
}

fn scheduled(sim: &Sim, event: CombatEvent, delay: u64) -> Event {
    Event::Scheduled {
        at: sim.tick + delay,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(event)),
    }
}
