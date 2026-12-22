use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

/// Refill every region's due nodes. Java calls `respawn(now)` once per battle
/// on the five tick step; the node deadlines use the simulation tick.
pub(super) fn handle(sim: &mut Sim) -> Result<Vec<Event>> {
    sim.gathering.respawn_all(sim.tick as i64);
    Ok(Vec::new())
}
