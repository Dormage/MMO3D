use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::game::combat::core::effects;
use crate::game::combat::state::effect::{ApplyOutcome, EffectApply};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, apply: EffectApply) -> Result<Vec<Event>> {
    let catalog = sim.catalogs.combat.clone();
    let target = apply.target;
    let Some(applied) = effects::apply(&mut sim.combat, &catalog, sim.tick, apply) else {
        return Ok(Vec::new());
    };
    let mut events = applied.events;
    if matches!(applied.outcome, ApplyOutcome::Ignored(_)) {
        return Ok(events);
    }
    let instance = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.effects.get(applied.outcome.id()))
        .cloned();
    let Some(instance) = instance else {
        return Ok(events);
    };
    if instance.next_tick > 0 {
        events.push(Event::Scheduled {
            at: instance.next_tick,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance: instance.id,
            })),
        });
    }
    if instance.expires_tick > 0 {
        events.push(Event::Scheduled {
            at: instance.expires_tick,
            phase: Phase::Cleanup,
            event: Box::new(Event::Combat(CombatEvent::EffectExpireDue {
                target,
                instance: instance.id,
            })),
        });
    }
    Ok(events)
}
