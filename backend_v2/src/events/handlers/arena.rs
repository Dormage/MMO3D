use anyhow::Result;

use crate::events::{ArenaEvent, Event};
use crate::game::services::arena;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, event: ArenaEvent) -> Result<Vec<Event>> {
    match event {
        ArenaEvent::Requested { conn, op, id } => Ok(arena::request(sim, conn, op, id)),
        ArenaEvent::Before { tick } => {
            arena::before(sim, tick);
            Ok(Vec::new())
        }
        ArenaEvent::After { tick } => Ok(arena::after(sim, tick)),
    }
}
