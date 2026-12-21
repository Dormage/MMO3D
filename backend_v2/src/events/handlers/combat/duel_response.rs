use anyhow::Result;

use crate::events::Event;
use crate::game::services::battle;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    target: i32,
    accept: bool,
) -> Result<Vec<Event>> {
    let Some(actor) = common::begin(sim, conn, sequence) else {
        return Ok(Vec::new());
    };
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    battle::answer(sim, &actor.region, actor.id, target as i64, accept);
    Ok(Vec::new())
}
