use anyhow::Result;

use crate::events::Event;
use crate::game::services::quest;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, reason: &str) -> Result<Vec<Event>> {
    quest::reject(sim, id, Some(reason));
    Ok(Vec::new())
}
