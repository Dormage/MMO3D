use anyhow::Result;

use crate::events::Event;
use crate::game::services::gathering;
use crate::sim::state::Sim;

/// Remove a hero that left the battle.
///
/// Java only cancels the leaving hero and removes it from its hero map. Other
/// actors keep their stale target until their own next turn handles the missing
/// victim, so a cast aimed at the leaving hero can still reach resolution.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    gathering::release_work(sim, actor);
    sim.combat.remove_actor(actor);
    Ok(Vec::new())
}
