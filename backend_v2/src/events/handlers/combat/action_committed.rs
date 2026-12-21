use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    if let Some(action) = sim
        .combat
        .actor_mut(actor)
        .and_then(|actor| actor.action.as_mut())
        && action.id == action_id
    {
        action.committed = true;
    }
    Ok(Vec::new())
}
