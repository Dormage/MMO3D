use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

/// Follow-up hook for appearance, quest inventory stamps, and other listeners.
pub(super) fn handle(_sim: &mut Sim, _id: i64) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
