use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::combat::state::action::DamageOrigin;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    source: i64,
    target: i64,
    amount: i32,
    origin: DamageOrigin,
) -> Result<Vec<Event>> {
    if amount <= 0
        || sim.combat.actor(target).is_none_or(|actor| actor.frozen)
        || sim
            .combat
            .actor(source)
            .is_some_and(|actor| actor.frozen)
    {
        return Ok(Vec::new());
    }
    let Some(actor) = sim.combat.actor_mut(target) else {
        return Ok(Vec::new());
    };
    let hp_before = actor.hp;
    let healed = actor.heal(amount);
    if healed <= 0 {
        return Ok(Vec::new());
    }
    Ok(vec![Event::Combat(CombatEvent::HealApplied {
        source,
        target,
        amount: healed,
        hp_before,
        hp_after: actor.hp,
        origin,
    })])
}
