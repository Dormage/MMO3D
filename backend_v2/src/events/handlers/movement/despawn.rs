use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    sim.world.despawn(id);
    Ok(vec![Event::Movement(MovementEvent::Despawned { id })])
}
