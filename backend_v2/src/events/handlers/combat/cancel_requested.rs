use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::cleanup;
use crate::sim::state::Sim;

/// Java `Battle.cancel`: drop the cast, pending skill, target, and inspection,
/// and stop automatic pursuit. The actor stays committed to a manual move.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim.combat.actor(actor).is_none() {
        return Ok(Vec::new());
    }
    Ok(cancel(sim, actor))
}

/// Shared cancel state change used by the cancellation event and duel end.
pub(super) fn cancel(sim: &mut Sim, actor: i64) -> Vec<Event> {
    cleanup::cancel(sim, actor)
}
