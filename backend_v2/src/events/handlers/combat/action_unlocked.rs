use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    if let Some(actor) = sim.combat.actor_mut(actor)
        && actor
            .action
            .as_ref()
            .is_some_and(|action| action.id == action_id)
    {
        actor.action = None;
    }
    Ok(Vec::new())
}
