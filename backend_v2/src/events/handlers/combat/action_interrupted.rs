use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    reason: String,
) -> Result<Vec<Event>> {
    eprintln!("[combat] action {action_id} on actor {actor} interrupted: {reason}");
    Ok(actions::interrupt(sim, actor, action_id, reason))
}
