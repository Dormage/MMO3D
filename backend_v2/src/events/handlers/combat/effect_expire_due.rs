use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::effects;
use crate::game::combat::state::effect::EffectRemoval;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, target: i64, instance: u64) -> Result<Vec<Event>> {
    let due = sim
        .combat
        .actor(target)
        .filter(|actor| !actor.frozen)
        .and_then(|actor| actor.effects.get(instance))
        .is_some_and(|effect| effect.expires_tick != 0 && effect.expires_tick <= sim.tick);
    if !due {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    Ok(effects::remove(
        &mut sim.combat,
        &catalog,
        target,
        instance,
        EffectRemoval::Expired,
    ))
}
