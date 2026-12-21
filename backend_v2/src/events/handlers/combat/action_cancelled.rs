use anyhow::Result;

use crate::events::{Event, presentation};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let Some(action) = actor_ref.action.as_ref() else {
        return Ok(Vec::new());
    };
    if action.id != action_id {
        return Ok(Vec::new());
    }
    let key = action.ability_key.clone();
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.action = actor_ref.suspended_action.take().map(|action| *action);
    }
    presentation::push(sim, Some(actor), "cancel", actor, 0, &key, 0);
    Ok(Vec::new())
}
