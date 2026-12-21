use anyhow::Result;

use crate::events::{Event, MovementEvent};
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
    Ok(vec![Event::Movement(MovementEvent::MoveRequested {
        id,
        destination,
        tick: sim.tick as i64,
    })])
}
