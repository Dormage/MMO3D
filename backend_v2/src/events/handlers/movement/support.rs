use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::state::action::ActionState;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn current(
    sim: &Sim,
    actor: i64,
    action_id: u64,
    key: &str,
) -> Option<ActionState> {
    sim.combat
        .actor(actor)
        .and_then(|actor| actor.action.clone())
        .filter(|action| action.id == action_id && action.ability_key == key)
}

pub(super) fn set_end_tick(sim: &mut Sim, actor: i64, action_id: u64, tick: u64) {
    if let Some(action) = sim
        .combat
        .actor_mut(actor)
        .and_then(|actor| actor.action.as_mut())
        && action.id == action_id
    {
        action.end_tick = action.end_tick.max(tick);
    }
}

pub(super) fn cancel(sim: &mut Sim, actor: i64, action_id: u64, message: &str) -> Vec<Event> {
    if let Some(actor) = sim.combat.actor_mut(actor) {
        actor.message = message.to_string();
    }
    vec![Event::Combat(CombatEvent::ActionCancelled { actor, action_id })]
}

#[allow(clippy::too_many_arguments)]
pub(super) fn arrival(
    actor: i64,
    action_id: u64,
    key: &str,
    expected_destination: Option<Point>,
    target: Option<i64>,
    range: f64,
    message: &str,
    at: u64,
) -> Event {
    Event::Scheduled {
        at,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::TravelArrival {
            actor,
            action_id,
            key: key.to_string(),
            expected_destination,
            target,
            range,
            message: message.to_string(),
        })),
    }
}
