use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, conn: ConnId, sequence: u16, region: u8) -> Result<Vec<Event>> {
    let Some(session) = sim.sessions.get_mut(&conn) else {
        sim.disconnect(conn);
        return Ok(Vec::new());
    };
    if session.transferring && crate::content::regions::code(&session.region) == region {
        session.transferring = false;
        session.ack = sequence;
        return Ok(Vec::new());
    }
    sim.disconnect(conn);
    Ok(Vec::new())
}
