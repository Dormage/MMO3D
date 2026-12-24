use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::effects;
use crate::sim::state::Sim;

/// Reduce every active shield on the target by a percentage, in place.
/// Java `ShatterSkillEvent.reduceShieldsByPercent` mutates shield stacks
/// directly so reapplication hooks do not run again.
pub(super) fn handle(sim: &mut Sim, target: i64, percent: i32) -> Result<Vec<Event>> {
    let Some(actor) = sim.combat.actor(target) else {
        return Ok(Vec::new());
    };
    let ids: Vec<u64> = actor
        .effects
        .entries()
        .iter()
        .filter(|effect| effect.is_shield() && effect.stacks > 0)
        .map(|effect| effect.id)
        .collect();
    if ids.is_empty() {
        return Ok(Vec::new());
    }
    if let Some(actor) = sim.combat.actor_mut(target) {
        for id in ids {
            if let Some(effect) = actor.effects.get_mut(id) {
                let reduction = effect.stacks * percent.max(0) / 100;
                effect.stacks = (effect.stacks - reduction).max(1);
            }
        }
    }
    let catalog = sim.catalogs.combat.clone();
    effects::rebuild_stats(&mut sim.combat, &catalog, target);
    Ok(Vec::new())
}
