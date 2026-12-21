use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    if let Some(actor) = sim.combat.actor_mut(actor) {
        let end = actor
            .action
            .as_ref()
            .filter(|action| action.id == action_id)
            .map(|action| action.end_tick);
        if let Some(end) = end {
            actor.engaged_until = end.max(actor.engaged_until);
        }
    }
    Ok(Vec::new())
}
