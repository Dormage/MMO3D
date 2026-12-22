use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::effects;
use crate::game::combat::state::effect::EffectRemoval;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    target: i64,
    instance: u64,
    reason: EffectRemoval,
) -> Result<Vec<Event>> {
    if sim.combat.actor(target).is_some_and(|actor| actor.frozen) {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    Ok(effects::remove(
        &mut sim.combat,
        &catalog,
        target,
        instance,
        reason,
    ))
}
