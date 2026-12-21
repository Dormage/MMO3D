//! Routes each connection event to one handler file.

use anyhow::Result;

use crate::events::{ConnectionEvent, Event};
use crate::sim::state::Sim;

mod closed;
mod opened;

pub fn handle(sim: &mut Sim, event: ConnectionEvent) -> Result<Vec<Event>> {
    match event {
        ConnectionEvent::Opened { conn } => opened::handle(sim, conn),
        ConnectionEvent::Closed { conn } => closed::handle(sim, conn),
    }
}
