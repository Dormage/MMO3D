use anyhow::Result;

use crate::events::Event;
use crate::sim::state::{ConnectionInfo, Sim};

pub(super) fn handle(sim: &mut Sim, conn: crate::ids::ConnId, local: bool) -> Result<Vec<Event>> {
    sim.connections.insert(
        conn,
        ConnectionInfo {
            local,
            ..ConnectionInfo::default()
        },
    );
    Ok(Vec::new())
}
