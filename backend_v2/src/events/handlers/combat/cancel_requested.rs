use anyhow::Result;

use crate::events::{Event, MovementEvent, presentation};
use crate::game::combat::core::actions;
use crate::game::models::movement::MovementOwner;
use crate::game::services::gathering;
use crate::sim::state::Sim;

/// Java `Battle.cancel`: drop the cast, pending skill, target, and inspection,
/// and stop automatic pursuit. The actor stays committed to a manual move.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim.combat.actor(actor).is_none() {
        return Ok(Vec::new());
    }
    Ok(cancel(sim, actor))
}

/// Shared cancel state change used by the cancellation event and duel end.
pub(super) fn cancel(sim: &mut Sim, actor: i64) -> Vec<Event> {
    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    let cancel_key = sim
        .combat
        .actor(actor)
        .and_then(actions::cast_action)
        .map(|action| action.ability_key.clone());
    let mut events = Vec::new();
    if let Some(key) = cancel_key {
        presentation::push(sim, Some(actor), "cancel", actor, 0, &key, 0);
    }
    gathering::release_work(sim, actor);
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.action = None;
        actor_ref.suspended_action = None;
        actor_ref.pending_skill = None;
        actor_ref.inspected = None;
        if actor_ref.target.take().is_some() {
            actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
        }
    }
    if owner == Some(MovementOwner::CombatChase) {
        events.push(Event::Movement(MovementEvent::StopRequested {
            id: actor,
            tick: sim.tick as i64,
        }));
    }
    events
}
