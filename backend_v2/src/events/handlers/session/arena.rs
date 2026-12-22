use anyhow::Result;

use crate::events::{ArenaEvent, Event};
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    payload: &[u8],
) -> Result<Vec<Event>> {
    if common::in_world(sim, conn).is_none() {
        return Ok(Vec::new());
    }
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if payload.len() != 5 {
        return Ok(Vec::new());
    }
    let op = payload[0];
    let id = i64::from(i32::from_be_bytes([
        payload[1], payload[2], payload[3], payload[4],
    ]));
    Ok(vec![Event::Arena(ArenaEvent::Requested { conn, op, id })])
}
