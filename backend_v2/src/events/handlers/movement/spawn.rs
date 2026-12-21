use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::services::world::WorldResult;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, region: String) -> Result<Vec<Event>> {
    let spawned = sim.world.spawn(id, &region) == WorldResult::Spawned;
    Ok(vec![if spawned {
        Event::Movement(MovementEvent::Spawned { id, region })
    } else {
        Event::Movement(MovementEvent::SpawnFailed { id })
    }])
}
