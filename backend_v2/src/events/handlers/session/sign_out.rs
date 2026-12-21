use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, conn: ConnId) -> Result<Vec<Event>> {
    if let Some(session) = sim.sessions.remove(&conn) {
        crate::game::services::session::retire(sim, &session);
    }
    sim.disconnect(conn);
    Ok(Vec::new())
}
