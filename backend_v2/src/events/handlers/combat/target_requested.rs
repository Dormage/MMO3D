use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    target: i64,
    action_id: Option<u64>,
) -> Result<Vec<Event>> {
    if actor == target || !sim.combat.hostile(actor, target) {
        return Ok(Vec::new());
    }
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        if actor_ref
            .action
            .as_ref()
            .is_some_and(|action| action_id.is_some_and(|id| action.id != id))
        {
            return Ok(Vec::new());
        }
        if actor_ref.target != Some(target) {
            actor_ref.target = Some(target);
            actor_ref.target_generation += 1;
        }
    }
    Ok(Vec::new())
}
