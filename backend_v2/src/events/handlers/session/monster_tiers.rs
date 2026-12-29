use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::sim::state::Sim;

/// The next tick frame sends the list, and again whenever the roster is edited.
pub(super) fn handle(sim: &mut Sim, conn: ConnId, sequence: u16) -> Result<Vec<Event>> {
    let Some(session) = sim.sessions.get_mut(&conn) else {
        sim.disconnect(conn);
        return Ok(Vec::new());
    };
    session.ack = sequence;
    session.tier_revision = Some(u64::MAX);
    Ok(Vec::new())
}
