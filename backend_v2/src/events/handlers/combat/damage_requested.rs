use anyhow::Result;

use crate::content::combat::Trigger;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::{damage, effects};
use crate::game::combat::state::action::{AbilityPhase, DamageOrigin, DamageSpec, HitReport};
use crate::sim::state::Sim;

use super::action_common;

pub(super) fn handle(
    sim: &mut Sim,
    source: i64,
    target: i64,
    spec: DamageSpec,
) -> Result<Vec<Event>> {
    let origin = spec.origin.clone();
    let hit = spec.hit;
    let total_hits = spec.total_hits;
    let final_request = spec.final_request;
    let slot = spec.slot;
    let action_state = match &origin {
        DamageOrigin::Ability { action_id, key, .. } => sim
            .combat
            .actor(source)
            .and_then(|actor| actor.action.clone())
            .filter(|state| state.id == *action_id && state.ability_key == *key),
        _ => None,
    };
    let catalog = sim.catalogs.combat.clone();
    let result = damage::apply(&mut sim.combat, &catalog, source, target, spec);
    let mut events = result.events;

    events.push(Event::Combat(CombatEvent::DamageApplied {
        source,
        target,
        amount: result.amount,
        absorbed: result.absorbed,
        hp_before: result.hp_before,
        hp_after: result.hp_after,
        origin: origin.clone(),
    }));
    if result.heal > 0 {
        let source_hp = sim.combat.actor(source).map_or(0, |actor| actor.hp);
        events.push(Event::Combat(CombatEvent::HealApplied {
            source,
            target: source,
            amount: result.heal,
            hp_before: source_hp - result.heal,
            hp_after: source_hp,
            origin: DamageOrigin::Passive,
        }));
    }
    if result.lethal {
        events.push(Event::Combat(CombatEvent::Defeated {
            actor: target,
            killer: Some(source),
        }));
    }

    let Some(state) = action_state else {
        return Ok(events);
    };
    if !final_request {
        return Ok(events);
    }

    // Hit-triggered passives run in the damage handler, before the ability's
    // follow-up event. A bonus request that takes over the final flag is
    // handled by the request it returns.
    let ability_key = state.ability_key.clone();
    let trigger = if result.lethal {
        Trigger::Kill
    } else {
        Trigger::Hit
    };
    let trigger_hit =
        effects::TriggerHit::new(trigger, source, target, slot, state.id, &state.ability_key)
            .with_damage(result.amount, result.raw, hit, total_hits, true);
    let passives = effects::trigger_effects(&sim.combat, &catalog, &trigger_hit);
    let bonus = passives.iter().any(|event| {
        matches!(
            event,
            Event::Combat(CombatEvent::DamageRequested { spec, .. })
                if spec.tags.iter().any(|tag| tag == "bonus")
        )
    });
    events.extend(passives);
    if bonus {
        return Ok(events);
    }

    let max_hp = sim.combat.actor(target).map_or(0, |actor| actor.max_hp());
    let fraction_before_first = state.fraction_before_first.unwrap_or_else(|| {
        if max_hp > 0 {
            result.hp_before as f64 / max_hp as f64
        } else {
            0.0
        }
    });
    if state.fraction_before_first.is_none()
        && let Some(action) = sim
            .combat
            .actor_mut(source)
            .and_then(|actor| actor.action.as_mut())
        && action.id == state.id
    {
        action.fraction_before_first = Some(fraction_before_first);
    }
    let report = HitReport {
        action_id: state.id,
        ability_key,
        target,
        hit,
        total_hits,
        damage: result.amount,
        hp_before: result.hp_before,
        hp_after: result.hp_after,
        fraction_before_first,
    };
    let phase = if result.lethal {
        AbilityPhase::OnKill(report)
    } else {
        AbilityPhase::AfterHit(report)
    };
    if let Some(event) = action_common::ability_event(&state, phase) {
        events.push(event);
    }
    Ok(events)
}
