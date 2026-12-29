use anyhow::Result;

use crate::ids::ConnId;
use crate::protocol::messages::session_ticket::SessionTicket;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
) -> Result<Vec<crate::events::Event>> {
    let Some(session) = sim.sessions.get_mut(&conn) else {
        sim.disconnect(conn);
        return Ok(Vec::new());
    };
    // A revive can move the hero between the first snapshot and this
    // request. The new scene will request its ticket after its own snapshot.
    if session.transferring {
        return Ok(Vec::new());
    }
    session.ack = sequence;
    if session.ticket.is_none() {
        let mut ticket = [0u8; 32];
        if let Err(error) = getrandom::fill(&mut ticket) {
            eprintln!("[session] generating resume ticket: {error}");
            return Ok(Vec::new());
        }
        session.ticket = Some(ticket);
    }
    let ticket = session.ticket.expect("ticket was just ensured").to_vec();
    sim.send(conn, sequence, &SessionTicket(ticket));
    Ok(Vec::new())
}
