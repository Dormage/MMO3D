use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::sim::state::Sim;

/// Snapshot the moving players before the tick listener runs. Java's
/// `MovementTickEvent` queues one advance per player here; this port passes
/// the snapshot to the listener tick so the advances can be queued after all
/// listener events while still using the same player set.
pub(super) fn handle(sim: &mut Sim, tick: i64) -> Result<Vec<Event>> {
    Ok(vec![Event::Session(SessionEvent::Tick {
        tick: tick as u64 + 1,
        moving: sim.world.moving_players(),
    })])
}
