//! Remove a dead monster after its death events have run.

use anyhow::Result;

use crate::events::{ChestEvent, Event};
use crate::sim::state::Sim;

/// Drop a monster that the population no longer owns.
///
/// Java removes it from its mob map without touching other actors. Heroes and
/// monsters notice the missing target on their next turn, so an executing cast
/// still reaches its normal resolution and cancels there.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim
        .combat
        .actor(actor)
        .is_none_or(|monster| !monster.is_monster())
    {
        return Ok(Vec::new());
    }
    sim.combat.remove_actor(actor);
    if sim.chests.contains_key(&actor) {
        return Ok(vec![Event::Chest(ChestEvent::Despawn { chest: actor })]);
    }
    Ok(Vec::new())
}
