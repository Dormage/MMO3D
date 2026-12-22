use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::game::combat::core::{effects, time};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, target: i64, instance: u64) -> Result<Vec<Event>> {
    let inactive = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster() && !super::common::battle_active(sim, actor));
    if inactive {
        return Ok(vec![Event::Scheduled {
            at: super::common::next_battle_step(sim),
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster: true,
            })),
        }]);
    }
    if sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_hero() && sim.tick < actor.duel_ready)
    {
        return Ok(vec![Event::Scheduled {
            at: super::common::next_battle_step(sim),
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster: false,
            })),
        }]);
    }
    let due = sim
        .combat
        .actor(target)
        .filter(|actor| !actor.frozen)
        .and_then(|actor| actor.effects.get(instance))
        .is_some_and(|effect| {
            effect.next_tick != 0
                && effect.next_tick <= sim.tick
                && (effect.expires_tick == 0 || effect.next_tick <= effect.expires_tick)
        });
    if !due {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    let mut events = effects::tick(&mut sim.combat, &catalog, sim.tick, target, instance);
    let next = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.effects.get(instance))
        .map(|effect| (effect.next_tick, effect.expires_tick));
    if let Some((next_tick, expires_tick)) = next
        && next_tick > 0
        && (expires_tick == 0 || next_tick <= expires_tick)
    {
        let monster = sim
            .combat
            .actor(target)
            .is_some_and(|actor| actor.is_monster());
        events.push(Event::Scheduled {
            at: time::step_ceiling(next_tick),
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
