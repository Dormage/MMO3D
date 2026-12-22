use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::game::combat::core::effects;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, target: i64, instance: u64) -> Result<Vec<Event>> {
    let due = sim
        .combat
        .actor(target)
        .filter(|actor| !actor.frozen)
        .and_then(|actor| actor.effects.get(instance))
        .is_some_and(|effect| effect.next_tick != 0 && effect.next_tick <= sim.tick);
    if !due {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    let mut events = effects::tick(&mut sim.combat, &catalog, sim.tick, target, instance);
    if let Some(next_tick) = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.effects.get(instance))
        .map(|effect| effect.next_tick)
        .filter(|next_tick| *next_tick > 0)
    {
        let monster = sim
            .combat
            .actor(target)
            .is_some_and(|actor| actor.is_monster());
        events.push(Event::Scheduled {
            at: next_tick,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster,
            })),
        });
    }
    Ok(events)
}
