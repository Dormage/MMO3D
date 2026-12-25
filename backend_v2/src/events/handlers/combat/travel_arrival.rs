//! Delayed Kite and Blood Rush completion after forced movement.

use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::combat::core::{actions, geometry, travel};
use crate::game::models::nav::Point;
use crate::game::services::travel::tile_key;
use crate::sim::state::Sim;

#[allow(clippy::too_many_arguments)]
pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    key: String,
    expected_destination: Option<Point>,
    target: Option<i64>,
    range: f64,
    message: String,
) -> Result<Vec<Event>> {
    if actions::current_action(sim, actor)
        .filter(|action| action.id == action_id && action.ability_key == key)
        .is_none()
    {
        return Ok(Vec::new());
    }
    if sim
        .combat
        .actor(actor)
        .is_none_or(|actor| actor.dead || actor.hp <= 0)
    {
        return Ok(Vec::new());
    }
    let Some(state) = travel::position_state(&sim.combat, &sim.world, actor) else {
        return Ok(Vec::new());
    };

    if state.moving {
        let next = sim.tick + 1;
        if let Some(action) = sim
            .combat
            .actor_mut(actor)
            .and_then(|actor| actor.action.as_mut())
            && action.id == action_id
        {
            action.end_tick = action.end_tick.max(next);
        }
        return Ok(vec![Event::Scheduled {
            at: next,
            phase: crate::events::event::Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::TravelArrival {
                actor,
                action_id,
                key,
                expected_destination,
                target,
                range,
                message,
            })),
        }]);
    }

    if let Some(expected) = expected_destination
        && tile_key(state.position) != tile_key(expected)
    {
        return Ok(cancel(sim, actor, action_id, &message));
    }

    if let Some(target_id) = target {
        let Some(target_actor) = sim.combat.actor(target_id) else {
            return Ok(cancel(sim, actor, action_id, &message));
        };
        if range > 0.0 && !in_range(sim, actor, target_id, range) {
            return Ok(cancel(sim, actor, action_id, &message));
        }
        if target_actor.is_hero() && (target_actor.dead || target_actor.hp <= 0) {
            return Ok(cancel(sim, actor, action_id, &message));
        }
    }

    Ok(vec![Event::Combat(CombatEvent::AbilitySetupFinished {
        actor,
        action_id,
        key,
    })])
}

fn in_range(sim: &Sim, actor: i64, target: i64, range: f64) -> bool {
    let Some(actor_position) = sim.combat.actor(actor).and_then(|actor| {
        crate::game::combat::monsters::live_position(&sim.world, actor)
    }) else {
        return false;
    };
    let Some(target_position) = sim.combat.actor(target).and_then(|actor| {
        crate::game::combat::monsters::live_position(&sim.world, actor)
    }) else {
        return false;
    };
    geometry::horizontal_distance(actor_position, target_position) <= range
}

fn cancel(sim: &mut Sim, actor: i64, action_id: u64, message: &str) -> Vec<Event> {
    if let Some(actor) = sim.combat.actor_mut(actor) {
        actor.message = message.to_string();
    }
    vec![Event::Combat(CombatEvent::ActionCancelled {
        actor,
        action_id,
    })]
}
