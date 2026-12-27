use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::game::combat::core::{effects, time};
use crate::game::combat::state::effect::{ApplyOutcome, EffectApply};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, apply: EffectApply) -> Result<Vec<Event>> {
    if sim
        .combat
        .actor(apply.target)
        .is_none_or(|actor| actor.frozen)
        || sim
            .combat
            .actor(apply.source)
            .is_some_and(|actor| actor.frozen)
    {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    let target = apply.target;
    let source = apply.source;
    let effect_id = apply.effect_id.clone();
    // A buff may cross the edge of a safe zone. Nothing harmful does.
    if sim.combat.sheltered(source, target)
        && catalog.effect(&effect_id).is_some_and(|effect| {
            ["debuff", "dot", "hard_control"]
                .iter()
                .any(|tag| effect.has_tag(tag))
        })
    {
        return Ok(Vec::new());
    }
    let Some(applied) = effects::apply(&mut sim.combat, &catalog, sim.tick, apply) else {
        return Ok(Vec::new());
    };
    let mut events = applied.events;
    // A debuff provokes a monster like damage does, even when it is resisted.
    if sim
        .combat
        .actor(source)
        .is_some_and(|actor| actor.is_hero())
        && sim
            .combat
            .actor(target)
            .is_some_and(|actor| actor.is_monster())
        && sim.combat.hostile(source, target)
    {
        events.push(Event::Combat(CombatEvent::MonsterAggro {
            actor: target,
            source,
        }));
    }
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
    if sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster())
        && catalog
            .effect(&effect_id)
            .is_some_and(|definition| definition.tags.iter().any(|tag| tag == "stun"))
    {
        let target_hint = sim.combat.actor(target).and_then(|actor| actor.target);
        events.push(crate::events::schedule_monster_think(
            sim,
            target,
            (sim.tick / 5 + 1) * 5,
            target_hint,
        ));
    }
    if let Some(definition) = catalog.effect(&effect_id)
        && definition
            .tags
            .iter()
            .any(|tag| tag == "stun" || tag == "root")
        && sim
            .combat
            .actor(target)
            .is_some_and(|actor| actor.is_hero())
    {
        sim.world.stop(target, sim.tick as i64);
    }
    let monster = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster());
    // Java stores the raw deadlines but checks them only in Battle.step, so
    // a dot applied with its next tick at seventeen first runs at twenty.
    if instance.next_tick > 0 {
        events.push(crate::events::scheduled_turn(
            sim,
            target,
            time::step_ceiling(instance.next_tick),
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectTickDue {
                target,
                instance: instance.id,
                monster,
            }),
        ));
    }
    if instance.expires_tick > 0 {
        events.push(crate::events::scheduled_turn(
            sim,
            target,
            time::step_ceiling(instance.expires_tick),
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectExpireDue {
                target,
                instance: instance.id,
                monster,
            }),
        ));
    }
    Ok(events)
}
