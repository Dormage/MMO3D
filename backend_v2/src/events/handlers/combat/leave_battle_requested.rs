use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::cleanup;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim.combat.actor(actor).is_none() {
        return Ok(Vec::new());
    }
    Ok(cleanup::leave_battle(sim, actor))
}
