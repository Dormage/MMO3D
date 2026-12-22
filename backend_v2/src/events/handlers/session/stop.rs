use anyhow::Result;

use crate::events::Event;
use crate::game::services::world::WorldResult;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(sim: &mut Sim, conn: ConnId, sequence: u16) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        return Ok(Vec::new());
    }
    let mut events = Vec::new();
    if sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.gathering.is_some())
    {
        events.extend(crate::events::handlers::combat::cancel_actor(sim, id));
    }
    let rejected = sim.world.stop(id, sim.tick as i64) != WorldResult::Stopped;
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
        session.rejected = rejected;
    }
    Ok(events)
}
