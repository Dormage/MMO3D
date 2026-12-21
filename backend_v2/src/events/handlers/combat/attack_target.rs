use anyhow::Result;

use crate::events::{CombatEvent, Event};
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
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    Ok(vec![Event::Combat(CombatEvent::TargetRequested {
        conn: Some(conn),
        sequence,
        actor: actor.id,
        target: common::wire_actor(target),
        action_id: None,
    })])
}
