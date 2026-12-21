use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    sim.world.revive(id);
    Ok(Vec::new())
}
