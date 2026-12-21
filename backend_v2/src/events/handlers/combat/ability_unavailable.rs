use anyhow::Result;

use crate::events::Event;
use crate::game::services::battle;
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    slot: u8,
    target: Option<i32>,
) -> Result<Vec<Event>> {
    let Some(actor) = sim.sessions.get(&conn).map(|session| {
        (
            session.character_id,
            session.region.clone(),
            session.transferring,
        )
    }) else {
        return Ok(Vec::new());
    };
    if actor.2 {
        return Ok(Vec::new());
    }
    let slot = usize::from(slot);
    let used = match target {
        Some(target) => battle::use_on(sim, &actor.1, actor.0, slot, i64::from(target)),
        None => battle::use_skill(sim, &actor.1, actor.0, slot),
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.rejected = slot == 0 || !used;
    }
    Ok(Vec::new())
}
