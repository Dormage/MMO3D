use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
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
    let mut changed = false;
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
            changed = true;
        }
    }
    if changed {
        return Ok(actions::schedule_auto_attack(sim, actor, sim.tick)
            .into_iter()
            .collect());
    }
    Ok(Vec::new())
}
