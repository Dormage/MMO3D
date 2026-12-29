use anyhow::Result;

use crate::content::combat::{ConsumeTrigger, Trigger};
use crate::events::{CombatEvent, DuelOutcome, Event, SurvivalEvent};
use crate::game::combat::core::time;
use crate::game::combat::core::{damage, effects};
use crate::game::combat::state::action::{AbilityPhase, DamageOrigin, DamageSpec, HitReport};
use crate::game::combat::state::effect::EffectApply;
use crate::game::services::population;
use crate::sim::state::Sim;

use super::action_common;
use super::monster_defense;

pub(super) fn handle(
    sim: &mut Sim,
    source: i64,
    target: i64,
    mut spec: DamageSpec,
) -> Result<Vec<Event>> {
    let pending = std::mem::take(&mut spec.pending_hits);
    let mut events = handle_one(sim, source, target, spec)?;
    for next in pending {
        events.push(Event::Combat(CombatEvent::DamageRequested {
            source,
            target,
            spec: next,
        }));
    }
    Ok(events)
}

fn handle_one(sim: &mut Sim, source: i64, target: i64, spec: DamageSpec) -> Result<Vec<Event>> {
    if sim.combat.actor(target).is_none_or(|actor| actor.hp <= 0) {
        return Ok(Vec::new());
    }
    // Chests are opened by hand. Stray area damage must not spill the loot.
    if sim
        .combat
        .actor(target)
        .and_then(|actor| actor.species())
        .is_some_and(population::is_chest)
    {
        return Ok(Vec::new());
    }
    let both_heroes = sim
        .combat
        .actor(source)
        .is_some_and(|actor| actor.is_hero())
        && sim
            .combat
            .actor(target)
            .is_some_and(|actor| actor.is_hero());
    if both_heroes
        && (sim.tick < sim.combat.actor(source).map_or(0, |actor| actor.duel_ready)
            || (sim.combat.dueling(source, target)
                && sim.tick < sim.combat.actor(target).map_or(0, |actor| actor.duel_ready))
            || !sim.combat.hostile(source, target))
    {
        return Ok(Vec::new());
    }
    if sim.combat.sheltered(source, target) {
        return Ok(Vec::new());
    }
    if sim.combat.actor(target).is_some_and(|actor| actor.frozen)
        || sim.combat.actor(source).is_some_and(|actor| actor.frozen)
    {
        return Ok(Vec::new());
    }
    let origin = spec.origin.clone();
    let from_effect = matches!(origin, DamageOrigin::Effect { .. });
    let hit = spec.hit;
    let total_hits = spec.total_hits;
    let final_request = spec.final_request;
    let triggers_attack_passives = spec.triggers_attack_passives;
    let slot = spec.slot;
    let is_bonus = spec.tags.iter().any(|tag| tag == "bonus");
    let is_followup = spec.tags.iter().any(|tag| tag == "followup");
    let skip_after_hit = spec.skip_after_hit;
    let action_state = match &origin {
        DamageOrigin::Ability { action_id, key, .. } => sim
            .combat
            .actor(source)
            .and_then(|actor| actor.action.clone())
            .filter(|state| state.id == *action_id && state.ability_key == *key),
        _ => None,
    };
    let duel_target = sim.combat.dueling(source, target) && sim.combat.hostile(source, target);
    let catalog = sim.catalogs.combat.clone();
    let direct = monster_defense::is_direct(&spec);
    let gate = monster_defense::before_damage(sim, source, target, sim.tick, direct);
    if gate.blocks() {
        return Ok(gate.events);
    }
    let mut spec = spec;
    spec.hp_floor = gate.floor;
    spec.discard_at_floor = gate.discard;
    spec.outgoing_bonus_percent += super::monster_turn::fury(sim, source);
    let mut events = gate.events;
    let has_attack = spec.tags.iter().any(|tag| tag == "attack");
    let has_skill = spec.tags.iter().any(|tag| tag == "skill");
    let mut counter_bonus: Option<i32> = None;
    if has_attack || has_skill {
        let (consumed, followups) =
            effects::consume_first_matching(&mut sim.combat, &catalog, source, |effect| {
                effect.consume_trigger == ConsumeTrigger::OnAttackOrSkill
                    && effect.has_tag("conditional_damage")
            });
        if let Some(effect) = consumed {
            spec.outgoing_bonus_percent += effects::damage_bonus_percent(&effect);
        }
        events.extend(followups);
    }
    if has_skill {
        let (consumed, followups) =
            effects::consume_first_matching(&mut sim.combat, &catalog, source, |effect| {
                effect.consume_trigger == ConsumeTrigger::None
                    && effect.has_tag("conditional_damage")
                    && effects::damage_bonus_percent(effect) != 0
            });
        if let Some(effect) = consumed {
            spec.outgoing_bonus_percent += effects::damage_bonus_percent(&effect);
        }
        events.extend(followups);
    }
    let dot_source = spec.dot_source;
    if !dot_source && !spec.skip_timed_block {
        let (timed_block, followups) =
            effects::consume_first_matching(&mut sim.combat, &catalog, target, |effect| {
                effect.effect_id == "timed_block"
            });
        if let Some(effect) = timed_block {
            spec.incoming_reduction_percent = (-effects::damage_bonus_percent(&effect)).max(0);
            let bonus = effect.value("counter_damage_bonus_percent");
            counter_bonus = Some(if bonus <= 0 { 200 } else { bonus });
        }
        events.extend(followups);
    }
    let mut result = damage::apply(
        &mut sim.combat,
        &catalog,
        &sim.world,
        sim.tick,
        source,
        target,
        spec,
    );
    events.extend(std::mem::take(&mut result.events));
    if result.floor_discarded {
        return Ok(events);
    }
    events.extend(monster_defense::after_damage(
        sim, source, target, sim.tick, direct, gate.after, &result,
    ));

    events.push(Event::Combat(CombatEvent::DamageApplied {
        source,
        target,
        amount: result.damage,
        absorbed: result.absorbed,
        hp_before: result.hp_before,
        hp_after: result.hp_after,
        origin: origin.clone(),
        dot_source,
    }));
    if result.damage > 0
        && [source, target].iter().any(|id| {
            sim.combat
                .actor(*id)
                .is_some_and(|actor| actor.is_hero() && actor.arena_match.is_some())
        })
    {
        events.push(Event::Survival(SurvivalEvent::Damage {
            source,
            target,
            amount: result.damage,
        }));
    }
    if !result.lethal
        && let Some(bonus) = counter_bonus
        && let Some(definition) = catalog.effect("counter_strike")
    {
        let apply = EffectApply::from_definition(definition, target, target, 1, 1)
            .with_value("damage_bonus_percent", bonus);
        events.push(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    }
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
    let source_monster = sim
        .combat
        .actor(source)
        .and_then(|actor| actor.species())
        .and_then(|species| catalog.monster(species))
        .cloned();
    if let Some(monster) = &source_monster
        && result.amount > 0
    {
        let source_actor = sim.combat.actor(source);
        let source_nova = source_actor.is_some_and(|actor| actor.nova_active());
        let source_ward = source_actor.map_or(0, |actor| actor.ward_owner());
        if matches!(origin, DamageOrigin::Ability { .. })
            && !is_bonus
            && !is_followup
            && monster.collector
            && !source_nova
            && source_ward == 0
        {
            let healed = sim
                .combat
                .actor_mut(source)
                .map_or(0, |actor| actor.heal(result.amount / 2));
            if healed > 0 {
                let source_hp = sim.combat.actor(source).map_or(0, |actor| actor.hp);
                events.push(Event::Combat(CombatEvent::HealApplied {
                    source,
                    target: source,
                    amount: healed,
                    hp_before: source_hp - healed,
                    hp_after: source_hp,
                    origin: DamageOrigin::Passive,
                }));
            }
        }
        if matches!(origin, DamageOrigin::Ability { .. })
            && !is_bonus
            && !is_followup
            && !monster.on_hit.is_empty()
            && result.amount < result.hp_before
        {
            let apply = sim
                .catalogs
                .combat
                .effect(&monster.on_hit)
                .map(|definition| {
                    let mut apply = EffectApply::from_definition(
                        definition,
                        source,
                        target,
                        monster.innate_tier,
                        monster.on_hit_stacks.max(1),
                    );
                    // Java `apply(h, m.onHit, ..., 7, -m.id, 0)` caps monster
                    // on-hit stacks at seven regardless of the effect catalog.
                    apply.max_stacks = 7;
                    apply
                });
            match apply {
                Some(apply) => {
                    events.push(Event::Combat(CombatEvent::EffectApplyRequested { apply }))
                }
                None => eprintln!(
                    "[combat] monster {} references unknown on-hit effect {}",
                    monster.id, monster.on_hit
                ),
            }
        }
    }
    if result.hp_after > 0
        && sim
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
    // Only the duel's own damage is given back when the duel ends.
    if !duel_target
        && let Some(actor) = sim.combat.actor_mut(target)
        && let Some(hp) = actor.duel_hp.as_mut()
    {
        *hp = (*hp - (result.hp_before - result.hp_after).max(0)).max(1);
    }
    if result.lethal && duel_target {
        events.push(Event::Combat(CombatEvent::DuelEndRequested {
            actor: target,
            outcome: DuelOutcome::Defeat,
        }));
        return Ok(events);
    }
    if result.lethal {
        events.push(Event::Combat(CombatEvent::Defeated {
            actor: target,
            killer: Some(source),
            from_effect,
        }));
    }
    if is_followup {
        return Ok(events);
    }

    let Some(state) = action_state else {
        return Ok(events);
    };
    let target_max = sim.combat.actor(target).map_or(0, |actor| actor.max_hp());
    if target_max > 0
        && result.hp_before > 0
        && let Some(action) = sim
            .combat
            .actor_mut(source)
            .and_then(|actor| actor.action.as_mut())
        && action.id == state.id
    {
        action
            .fractions
            .entry(target)
            .or_insert(result.hp_before as f64 / target_max as f64);
        if skip_after_hit {
            action.skip_after_hit.insert(target);
        }
    }
    if is_bonus {
        // The bonus request carries the base hit's final flag. A bonus from
        // an earlier multi-hit request must not finish the action.
        if !final_request {
            return Ok(events);
        }
        return finish_action(
            sim, events, state, result, hit, total_hits, source, target, true,
        );
    }
    let attacks = has_attack && triggers_attack_passives;
    if !final_request && !result.lethal && !attacks {
        return Ok(events);
    }

    let trigger = if result.lethal {
        Trigger::Kill
    } else {
        Trigger::Hit
    };
    let trigger_hit =
        effects::TriggerHit::new(trigger, source, target, slot, state.id, &state.ability_key)
            .with_damage(result.amount, result.raw, hit, total_hits, final_request);
    let passives = if has_attack {
        if triggers_attack_passives {
            effects::trigger_effects(&sim.combat, &catalog, &trigger_hit)
        } else {
            Vec::new()
        }
    } else if final_request || result.lethal {
        effects::trigger_effects(&sim.combat, &catalog, &trigger_hit)
    } else {
        Vec::new()
    };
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
    if !final_request && !result.lethal {
        return Ok(events);
    }
    let survived = !result.lethal;
    finish_action(
        sim, events, state, result, hit, total_hits, source, target, survived,
    )
}

#[allow(clippy::too_many_arguments)]
fn finish_action(
    sim: &mut Sim,
    mut events: Vec<Event>,
    state: crate::game::combat::state::action::ActionState,
    result: crate::game::combat::core::damage::DamageResult,
    hit: i32,
    total_hits: i32,
    source: i64,
    target: i64,
    survived: bool,
) -> Result<Vec<Event>> {
    let ability_key = state.ability_key.clone();
    let max_hp = sim.combat.actor(target).map_or(0, |actor| actor.max_hp());
    let fraction_before_first = sim
        .combat
        .actor(source)
        .and_then(|actor| actor.action.as_ref())
        .filter(|action| action.id == state.id)
        .and_then(|action| action.fractions.get(&target).copied())
        .unwrap_or_else(|| {
            if max_hp > 0 {
                result.hp_before as f64 / max_hp as f64
            } else {
                0.0
            }
        });
    let skip_after_hit = sim
        .combat
        .actor(source)
        .and_then(|actor| actor.action.as_ref())
        .filter(|action| action.id == state.id)
        .is_some_and(|action| action.skip_after_hit.contains(&target));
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
        skip_after_hit,
    };
    let phase = if survived {
        AbilityPhase::AfterHit(report)
    } else {
        AbilityPhase::OnKill(report)
    };
    if let Some(event) = action_common::ability_event(&state, phase) {
        events.push(event);
    }
    Ok(events)
}
