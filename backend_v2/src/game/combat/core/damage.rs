//! One damage request from the first formula to hit-point loss.
//!
//! An ability or effect plugin creates a `DamageSpec`. The damage handler
//! consumes conditional effects, then calls this function. The order matches
//! Java `DamagePipeline.resolve` and `ApplyDamageToEntityEvent`.

use crate::content::combat::{CombatCatalog, ConsumeTrigger};
use crate::events::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::effects;
use crate::game::combat::effects as behaviors;
use crate::game::combat::state::action::{DamageSpec, Mitigation};
use crate::game::combat::state::effect::{EffectApply, EffectRemoval};
use crate::game::combat::state::world::CombatWorld;

/// The result of one request. `amount` is hit points lost, while `damage` is
/// the amount after mitigation before the target hit-point cap.
pub struct DamageResult {
    pub amount: i32,
    pub absorbed: i32,
    pub hp_before: i32,
    pub hp_after: i32,
    pub lethal: bool,
    pub raw: i32,
    pub damage: i32,
    pub heal: i32,
    pub floor_triggered: bool,
    pub floor_discarded: bool,
    pub events: Vec<Event>,
}

impl DamageResult {
    fn empty(hp: i32) -> Self {
        Self {
            amount: 0,
            absorbed: 0,
            hp_before: hp,
            hp_after: hp,
            lethal: false,
            raw: 0,
            damage: 0,
            heal: 0,
            floor_triggered: false,
            floor_discarded: false,
            events: Vec::new(),
        }
    }
}

pub fn apply(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    navigation: &crate::game::services::world::World,
    now: u64,
    source: i64,
    target: i64,
    spec: DamageSpec,
) -> DamageResult {
    let Some(source_actor) = world.actor(source).cloned() else {
        return DamageResult::empty(0);
    };
    let Some(target_actor) = world.actor(target).cloned() else {
        return DamageResult::empty(0);
    };
    if target_actor.hp <= 0 {
        return DamageResult::empty(target_actor.hp);
    }

    let ignores_all = spec.mitigation != Mitigation::Normal;
    let raid_direct = spec.is_direct();
    let mut events = Vec::new();

    // Rust abilities already turn scaling into base power with
    // `DamageCalculator.calculateActionPower`. Keep the old generic form for
    // direct test requests that still supply multipliers.
    let attack = source_actor.attack_power() as f64;
    let skill_power = source_actor.skill_power() as f64;
    let mut power = spec.base as f64
        + attack * spec.attack_multiplier
        + skill_power * spec.skill_multiplier
        + spec.flat_bonus as f64;
    if let Some(scale) = spec.gap_scale {
        power *= scale;
    }
    power *= spec.multiplier_percent as f64 / 100.0;
    let raw = power.round().max(1.0) as i32;

    let after_outgoing = raw * (100 + spec.outgoing_bonus_percent).max(0) / 100;
    let after_incoming = after_outgoing * (100 - spec.incoming_reduction_percent).max(0) / 100;

    let shield_total = if ignores_all {
        0
    } else {
        target_actor.effects.total_shield().max(0)
    };
    let absorbed = shield_total.min(after_incoming.max(0));
    let after_shield = after_incoming.max(0) - absorbed;

    let final_before_caps = if after_shield == 0 {
        0
    } else if ignores_all {
        after_shield
    } else {
        let defense = target_actor.defense().max(0);
        (after_shield * 100 / (100 + defense)).max(1)
    };
    let mut amount = final_before_caps;

    if absorbed > 0
        && let Some(actor) = world.actor_mut(target)
    {
        let (remaining, removed) = actor.effects.absorb_shield_damage(absorbed);
        amount += remaining;
        for effect in removed {
            if let Some(behavior) = behaviors::get(&effect.effect_id) {
                let ctx = EffectCtx::new(world, catalog, effect.source, target, effect.id);
                events.extend(behavior.on_expire(&ctx, &effect));
            }
            events.push(Event::Combat(CombatEvent::EffectRemoved {
                target,
                instance: effect.id,
                reason: EffectRemoval::Depleted,
            }));
        }
        effects::rebuild_stats(world, catalog, target);
    }

    amount = crate::game::combat::raid::adjust_damage(
        world,
        navigation,
        now,
        source,
        target,
        amount,
        raid_direct,
    );

    let hp_before = target_actor.hp;
    let mut floor_triggered = false;
    let mut floor_discarded = false;
    if let Some(floor) = spec.hp_floor {
        let floor = floor.clamp(0, hp_before);
        if amount > 0 && hp_before - amount <= floor {
            floor_triggered = true;
            if spec.discard_at_floor {
                floor_discarded = true;
                amount = 0;
            } else {
                amount = hp_before - floor;
            }
        }
    }
    let final_damage = amount;

    let dealt = amount.min(hp_before);
    let hp_after = hp_before - dealt;
    if let Some(actor) = world.actor_mut(target) {
        if dealt > 0
            && actor.arena_match.is_none()
            && actor
                .species()
                .is_some_and(|s| !crate::game::services::population::drops_essence(s))
        {
            if hp_before >= actor.max_hp() {
                actor.relic_hits.clear();
            }
            if source_actor.is_hero() {
                actor.relic_hits.insert(source, now);
            }
        }
        actor.hp = hp_after;
    }
    let lethal = hp_after <= 0;

    let lifesteal_percent = if spec
        .tags
        .iter()
        .any(|tag| tag == "attack" || tag == "skill")
    {
        world
            .actor(source)
            .and_then(|actor| actor.effects.find_by_key("lifesteal"))
            .map(|effect| effect.value("lifesteal_percent_per_stack") * effect.stacks)
            .unwrap_or(0)
            .max(0)
            + source_actor.lifesteal()
    } else {
        0
    };
    let mut heal = 0;
    if final_damage > 0 && lifesteal_percent > 0 && source != target {
        let healing = final_damage * lifesteal_percent / 100;
        if healing > 0
            && let Some(actor) = world.actor_mut(source)
        {
            heal = actor.heal(healing);
        }
    }

    // Java consumes target hit-taken effects even when the hit dealt no damage,
    // after the attacker's lifesteal heal.
    events.extend(effects::consume(
        world,
        catalog,
        target,
        ConsumeTrigger::OnHitTaken,
    ));

    if final_damage > 0 && !lethal {
        let revenge = world
            .actor(target)
            .and_then(|actor| actor.effects.find_by_key("revenge_stack"))
            .cloned();
        if let Some(effect) = revenge {
            let stacks_per_hit = effect.value("stacks_per_hit");
            if stacks_per_hit > 0
                && let Some(definition) = catalog.effect("revenge_stack")
            {
                let apply = EffectApply::from_definition(
                    definition,
                    target,
                    target,
                    effect.tier,
                    stacks_per_hit,
                )
                .with_value("stacks_per_hit", stacks_per_hit);
                events.push(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
            }
        }
    }

    DamageResult {
        amount: dealt,
        absorbed,
        hp_before,
        hp_after,
        lethal,
        raw,
        damage: final_damage,
        heal,
        floor_triggered,
        floor_discarded,
        events,
    }
}
