use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(_sim: &mut Sim, _id: i64) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
