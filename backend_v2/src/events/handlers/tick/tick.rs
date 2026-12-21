use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::sim::state::Sim;

pub(super) fn handle(_sim: &mut Sim, tick: u64) -> Result<Vec<Event>> {
    Ok(vec![Event::Movement(MovementEvent::Tick {
        tick: tick as i64,
    })])
}
