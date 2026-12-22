use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::game::combat::core::{effects, time};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, target: i64, instance: u64) -> Result<Vec<Event>> {
    if sim
        .combat
        .actor(target)
        .is_some_and(|actor| super::common::sleeping_lair_raid(sim, actor))
    {
        return Ok(Vec::new());
    }
    let dead = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.dead || actor.hp <= 0);
    if dead {
        let Some(actor) = sim.combat.actor(target) else {
            return Ok(Vec::new());
        };
        if actor.is_monster() {
            return Ok(Vec::new());
        }
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            target,
            super::common::next_battle_step(sim),
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster: false,
            }),
        )]);
    }
    let inactive = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster() && !super::common::battle_active(sim, actor));
    if inactive {
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            target,
            super::common::next_battle_step(sim),
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster: true,
            }),
        )]);
    }
    let mut events = super::common::resolve_duel(sim, target);
    if sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_hero() && sim.tick < actor.duel_ready)
    {
        events.push(crate::events::scheduled_turn(
            sim,
            target,
            super::common::next_battle_step(sim),
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster: false,
            }),
        ));
        return Ok(events);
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
        return Ok(events);
    }
    let catalog = sim.catalogs.combat.clone();
    events.extend(effects::tick(
        &mut sim.combat,
        &catalog,
        sim.tick,
        target,
        instance,
    ));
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
        events.push(crate::events::scheduled_turn(
            sim,
            target,
            time::step_ceiling(next_tick),
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance,
                monster,
            }),
        ));
    }
    Ok(events)
}
