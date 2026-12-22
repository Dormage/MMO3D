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
    let Some(session) = sim.sessions.get_mut(&conn) else {
        sim.disconnect(conn);
        return Ok(Vec::new());
    };
    if session.transferring {
        return Ok(Vec::new());
    }
    // Java acknowledges these malformed requests and then ignores the body.
    // Move, stop, gather, and other malformed payloads still disconnect.
    if matches!(
        message_type,
        MessageType::AttackTargetRequest
            | MessageType::TargetEntityRequest
            | MessageType::UseGearSkillRequest
            | MessageType::DuelRequest
            | MessageType::DuelResponse
    ) {
        session.ack = sequence;
        return Ok(Vec::new());
    }
    eprintln!(
        "[session] connection {}: invalid {message_type:?} body (sequence {sequence}); closing",
        conn.0
    );
    sim.disconnect(conn);
    Ok(Vec::new())
}
