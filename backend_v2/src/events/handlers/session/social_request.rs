use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::game::services::social;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: crate::ids::ConnId,
    sequence: u16,
    payload: &[u8],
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
    if payload.len() > 1024 {
        return Ok(Vec::new());
    }
    let text = String::from_utf8_lossy(payload);
    let touched = social::request(sim, id, &text, sim.tick);
    Ok(touched
        .into_iter()
        .map(|id| Event::Quest(QuestEvent::TouchInventory { id }))
        .collect())
}
