use anyhow::Result;

use crate::events::Event;

use crate::game::models::position::WorldPosition;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    destination: WorldPosition,
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        return Ok(Vec::new());
    }
    let tick = sim.tick as i64;
    let events = super::super::movement::manual_move(sim, id, destination, tick);
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.rejected = events.is_none();
    }
    Ok(events.unwrap_or_default())
}
