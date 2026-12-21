use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(
    _sim: &mut Sim,
    _id: i64,
    _origin: String,
    _destination: String,
) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
