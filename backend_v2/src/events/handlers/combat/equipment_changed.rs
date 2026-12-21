use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(_sim: &mut Sim, _actor: i64, _slot: String) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
