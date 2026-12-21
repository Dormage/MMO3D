//! Remove a dead monster after its death events have run.

use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim
        .combat
        .actor(actor)
        .is_some_and(|monster| monster.is_monster() && monster.dead)
    {
        sim.combat.actors.shift_remove(&actor);
    }
    Ok(Vec::new())
}
