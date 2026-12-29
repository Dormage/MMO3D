use anyhow::Result;

use crate::events::Event;
use crate::events::session::ClientReply;
use crate::game::services::guild;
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
    let Some(request) = crate::protocol::requests::guild(payload) else {
        return Ok(Vec::new());
    };
    Ok(guild::request(
        sim,
        ClientReply { conn, sequence },
        &request,
    ))
}
