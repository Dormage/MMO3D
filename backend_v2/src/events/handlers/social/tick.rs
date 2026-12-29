use anyhow::Result;

use crate::events::Event;
use crate::game::services::social;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64) -> Result<Vec<Event>> {
    social::tick(sim, tick);
    crate::game::services::guild::tick(sim, tick);
    Ok(Vec::new())
}
