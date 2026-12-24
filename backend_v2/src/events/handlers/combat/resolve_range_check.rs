use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    target: Option<i64>,
    range: f64,
    message: String,
) -> Result<Vec<Event>> {
    let Some(state) = actions::current_action(sim, actor) else {
        return Ok(Vec::new());
    };
    if state.id != action_id {
        return Ok(Vec::new());
    }
    if target.is_some_and(|target| actions::target_in_charge_range(sim, actor, target, range)) {
        return Ok(Vec::new());
    }
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.message = message;
    }
    super::action_cancelled::handle(sim, actor, action_id)?;
    Ok(Vec::new())
}
