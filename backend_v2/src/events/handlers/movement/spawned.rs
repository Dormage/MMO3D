use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

// Transition facts gain listeners as combat, quests, and session packets are ported.
pub(super) fn handle(_sim: &mut Sim, _id: i64, _region: String) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
