use anyhow::Result;

use crate::events::Event;
use crate::game::models::position::WorldPosition;
use crate::game::services::battle;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    destination: WorldPosition,
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        return Ok(Vec::new());
    }
    let region = sim
        .sessions
        .get(&conn)
        .map(|session| session.region.clone())
        .unwrap_or_default();
    let rejected = !battle::move_hero(sim, &region, id, destination, sim.tick as i64);
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.rejected = rejected;
    }
    Ok(Vec::new())
}
