//! One damage request from first modifier to hit-point loss.
//!
//! An ability or effect plugin creates a `DamageSpec`. The damage handler calls
//! this function. The function runs the plugins, mutates the two actors, and
//! returns the events the handler should queue.

use crate::content::combat::{CombatCatalog, Trigger};
use crate::events::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::core::context::DamageCtx;
use crate::game::combat::core::effects;
use crate::game::combat::effects as behaviors;
use crate::game::combat::state::action::{DamageSpec, Mitigation};
use crate::game::combat::state::effect::EffectRemoval;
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
    mut spec: DamageSpec,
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

    let direct = spec.mitigation == Mitigation::Direct;
    let raid_direct = spec.is_direct();
    let piercing = spec.mitigation == Mitigation::Piercing;
    let mut events = Vec::new();

    // Source-side outgoing modifiers. Plugins decide which requests they
    // touch through the spec tags, so attack bonuses work on direct hits too.
    let source_effects = source_actor.effects.entries().to_vec();
    for effect in &source_effects {
        let Some(behavior) = behaviors::get(&effect.effect_id) else {
            continue;
        };
        let ctx = DamageCtx {
            world,
            catalog,
            source,
            target,
            loss: 0,
            incoming: false,
        };
        events.extend(behavior.modify_damage(&ctx, effect, &mut spec));
    }

    let attack = source_actor.attack_power() as f64;
    let magic = source_actor.magic() as f64;
    let mut power = spec.base as f64
        + attack * spec.attack_multiplier
        + magic * spec.skill_multiplier
        + spec.flat_bonus as f64;
    if let Some(scale) = spec.gap_scale {
        power *= scale;
    }
    power *= spec.multiplier_percent as f64 / 100.0;
    let raw = power.round().max(1.0) as i32;
    spec.raw = raw;
    let mut amount = raw;
    if spec.hit == 1 && spec.bonus_percent != 0 {
        amount = amount * (100 + spec.bonus_percent) / 100;
    }
    spec.amount = amount;

    let hp_before = target_actor.hp;
    let mut absorbed = 0;
    let mut depleted = Vec::new();

    if !direct {
        // Target-side incoming cuts run before shields. `timed_block` lives
        // here and mutates the current amount directly.
        let target_effects = target_actor.effects.entries().to_vec();
        for effect in &target_effects {
            let Some(behavior) = behaviors::get(&effect.effect_id) else {
                continue;
            };
            let ctx = DamageCtx {
                world,
                catalog,
                source,
                target,
                loss: 0,
                incoming: true,
            };
            events.extend(behavior.modify_damage(&ctx, effect, &mut spec));
        }
        amount = spec.amount.max(0);

        if !piercing {
            if target_actor.is_hero()
                && let Some(actor) = world.actor_mut(target)
            {
                let remaining = actor.effects.absorb_shield_damage(amount);
                absorbed = amount - remaining;
                amount = remaining;
                for effect in actor.effects.entries() {
                    if effect.has_tag("shield") && effect.stacks <= 0 {
                        depleted.push(effect.id);
                    }
                }
            }
            if amount > 0 {
                let defense = target_actor.defense().max(0);
                amount = (amount * 100 / (100 + defense)).max(1);
            }
        }
    }

    for instance in depleted {
        events.push(Event::Combat(CombatEvent::EffectRemoved {
            target,
            instance,
            reason: EffectRemoval::Depleted,
        }));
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
    spec.amount = amount;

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
            spec.amount = amount;
        }
    }

    // Hit-taken triggers see the loss before hit points are removed. The old
    // code runs `revenge_on_damage` at this point in the order. Direct hero
    // strikes set the leech flag and skip this trigger. A discarded floor hit
    // returns before the old code reaches these triggers.
    if amount > 0 && !spec.lifesteal && !spec.tags.iter().any(|tag| tag == "no_revenge") {
        let hit = effects::TriggerHit::new(Trigger::HitTaken, target, source, 0, 0, "")
            .with_damage(amount, 0, 0, 0, false);
        events.extend(effects::trigger_effects(world, catalog, &hit));
    }

    let dealt = amount.min(hp_before);
    let hp_after = hp_before - dealt;
    if let Some(actor) = world.actor_mut(target) {
        actor.hp = hp_after;
    }
    let lethal = hp_after <= 0;

    let mut heal = 0;
    if spec.lifesteal && dealt > 0 {
        let amount = dealt * source_actor.lifesteal() / 100;
        if amount > 0
            && let Some(actor) = world.actor_mut(source)
        {
            heal = actor.heal(amount);
        }
    }

    DamageResult {
        amount: dealt,
        absorbed,
        hp_before,
        hp_after,
        lethal,
        raw,
        damage: amount,
        heal,
        floor_triggered,
        floor_discarded,
        events,
    }
}
