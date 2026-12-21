use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, percent: i32) -> Result<Vec<Event>> {
    sim.world.speed(id, percent);
    Ok(Vec::new())
}
