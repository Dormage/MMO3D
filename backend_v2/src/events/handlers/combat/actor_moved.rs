use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

/// Copy the authoritative world position into the combat actor.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(snapshot) = sim.world.snapshot(actor) else {
        return Ok(Vec::new());
    };
    if let Some(combatant) = sim.combat.actor_mut(actor) {
        combatant.point = Some(snapshot.position);
        combatant.region = Some(snapshot.region);
    }
    sim.combat.sync_monster_cell(actor);
    Ok(Vec::new())
}
