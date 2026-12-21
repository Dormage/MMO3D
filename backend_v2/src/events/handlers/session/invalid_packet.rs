use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::protocol::MessageType;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    message_type: MessageType,
) -> Result<Vec<Event>> {
    if sim
        .sessions
        .get(&conn)
        .is_some_and(|session| session.transferring)
    {
        return Ok(Vec::new());
    }
    eprintln!(
        "[session] connection {}: invalid {message_type:?} body (sequence {sequence}); closing",
        conn.0
    );
    sim.disconnect(conn);
    Ok(Vec::new())
}
