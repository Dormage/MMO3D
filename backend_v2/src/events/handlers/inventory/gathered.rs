use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

/// Follow-up hook for quest GATHER progress.
pub(super) fn handle(_sim: &mut Sim, _id: i64, _key: String, _amount: i32) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
