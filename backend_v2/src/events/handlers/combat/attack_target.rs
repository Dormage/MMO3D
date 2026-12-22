use anyhow::Result;

use crate::events::Event;

use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    target: i32,
) -> Result<Vec<Event>> {
    let Some(actor) = common::begin(sim, conn, sequence) else {
        return Ok(Vec::new());
    };
    common::mark_reply(sim, conn);
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    super::target_requested::handle(
        sim,
        Some(conn),
        sequence,
        actor.id,
        common::wire_actor(target),
        None,
    )
}
