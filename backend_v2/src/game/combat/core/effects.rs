//! Effect container operations shared by the event handlers.
//!
//! The container stores instances. These functions run the matching behavior
//! plugin, rebuild stat modifiers, and return events for the handler to queue.

use crate::content::combat::{CombatCatalog, ConsumeTrigger, Trigger};
use crate::events::combat::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::time::{duration_ticks, period_ticks};
use crate::game::combat::effects;
use crate::game::combat::state::action::ActionId;
use crate::game::combat::state::effect::{
    ApplyOutcome, EffectApply, EffectId, EffectInstance, EffectRemoval,
};
use crate::game::combat::state::world::CombatWorld;

/// Remove every combat effect except the passive gear carriers. Java clears
/// `effects`, `sourced`, and `disruption` on defeat, duel end, and travel, but
/// passives are gear stats there and remain available. Every removed instance
/// runs `onExpire`, including the final stack of a depleted shield.
pub fn clear_effects(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
) -> Vec<Event> {
    let removed = world
        .actor_mut(actor_id)
        .map(|actor| actor.effects.remove_where(|effect| !effect.carrier))
        .unwrap_or_default();
    rebuild_stats(world, catalog, actor_id);
    let mut events = Vec::new();
    for effect in &removed {
        if let Some(behavior) = effects::get(&effect.effect_id) {
            let ctx = EffectCtx::new(world, catalog, effect.source, effect.target, effect.id);
            events.extend(behavior.on_expire(&ctx, effect));
        }
    }
    events
}

/// Rebuild the actor's modifiers from its base sheet and active effects.
///
/// The actor's base values stay untouched. Effect-owned modifiers are cleared
/// and each active effect behavior adds them again in container order.
pub fn rebuild_stats(world: &mut CombatWorld, catalog: &CombatCatalog, actor_id: i64) {
    let Some(actor) = world.actor(actor_id) else {
        return;
    };
    let entries = actor.effects.entries().to_vec();
    let mut sheet = actor.stats.clone();
    sheet.clear_modifiers();
    for effect in &entries {
        let Some(behavior) = effects::get(&effect.effect_id) else {
            continue;
        };
        let ctx = EffectCtx::new(world, catalog, effect.source, effect.target, effect.id);
        behavior.modify_stats(&ctx, effect, &mut sheet);
    }
    if let Some(actor) = world.actor_mut(actor_id) {
        actor.stats = sheet;
        actor.refresh_maximum();
    }
}

/// Apply one incoming effect after target-side modification hooks.
pub struct Applied {
    pub outcome: ApplyOutcome,
    pub events: Vec<Event>,
}

pub fn apply(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    now: u64,
    mut incoming: EffectApply,
) -> Option<Applied> {
    let definition = catalog.effect(&incoming.effect_id)?;
    let behavior = effects::get(&incoming.effect_id)?;
    let target = incoming.target;
    if world
        .actor(target)
        .and_then(|actor| actor.species())
        .and_then(|species| catalog.monster(species))
        .is_some_and(|monster| definition.is_immune_to(&monster.immune_tags))
    {
        return None;
    }

    incoming.policy = behavior.stack_policy();
    incoming.scope = behavior.stack_scope();
    if incoming.max_stacks <= 0 {
        incoming.max_stacks = behavior.max_stacks();
    }
    incoming.consume_trigger = behavior.consume_trigger();
    incoming.shield = behavior.is_shield();
    incoming.duration_ticks = incoming
        .duration_override
        .unwrap_or_else(|| duration_ticks(behavior.duration_ms()));
    incoming.period_ticks = if definition.carrier {
        0
    } else {
        incoming
            .period_override
            .unwrap_or_else(|| period_ticks(behavior.tick_interval_ms()))
    };
    incoming.wire_source = world.wire_source(incoming.source);
    for (key, value) in behavior.default_values() {
        incoming.values.entry((*key).to_string()).or_insert(*value);
    }
    let mut events = Vec::new();

    let guarded_control = definition.has_tag("hard_control")
        && (definition.has_tag("stun") || definition.has_tag("root"));
    if guarded_control {
        let has_interrupt_guard = world.actor(target).is_some_and(|actor| {
            actor
                .effects
                .entries()
                .iter()
                .any(|effect| effect.effect_id == "interrupt_guard")
        });
        if has_interrupt_guard {
            return None;
        }
        let guard = world.actor(target).and_then(|actor| {
            actor
                .effects
                .entries()
                .iter()
                .filter(|effect| effect.effect_id == "iron_will_cc_guard")
                .min_by_key(|effect| effect.order)
                .cloned()
        });
        if let Some(mut guard) = guard {
            incoming.duration_ticks /= 2;
            guard.stacks -= 1;
            if guard.stacks <= 0 {
                let guard_behavior = effects::get(&guard.effect_id);
                if let Some(guard_behavior) = guard_behavior {
                    let ctx = EffectCtx::new(world, catalog, guard.source, guard.target, guard.id);
                    events.extend(guard_behavior.on_expire(&ctx, &guard));
                }
                if let Some(actor) = world.actor_mut(target) {
                    actor.effects.remove(guard.id);
                }
                rebuild_stats(world, catalog, target);
                events.push(Event::Combat(CombatEvent::EffectRemoved {
                    target,
                    instance: guard.id,
                    reason: EffectRemoval::Depleted,
                }));
            } else if let Some(actor) = world.actor_mut(target)
                && let Some(current) = actor.effects.get_mut(guard.id)
            {
                current.stacks = guard.stacks;
            }
        }
    }

    let ctx = EffectCtx::new(world, catalog, incoming.source, incoming.target, 0);
    events.extend(behavior.on_apply(&ctx, &mut incoming));

    let mut next_id = world.alloc_effect_id();
    let outcome = world
        .actor_mut(target)?
        .effects
        .apply(incoming.clone(), now, &mut next_id);
    let id = outcome.id();
    if let Some(actor) = world.actor_mut(target)
        && let Some(instance) = actor.effects.get_mut(id)
    {
        for (key, value) in &incoming.values {
            instance.values.insert(key.clone(), *value);
        }
    }
    rebuild_stats(world, catalog, target);
    Some(Applied { outcome, events })
}

/// Remove one effect and run its expire hook. Java calls `onExpire` for every
/// removal path, not only deadline expiry.
pub fn remove(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    target: i64,
    instance: EffectId,
    _reason: EffectRemoval,
) -> Vec<Event> {
    let Some(instance) = world
        .actor(target)
        .and_then(|actor| actor.effects.get(instance))
        .cloned()
    else {
        return Vec::new();
    };
    let instance_id = instance.id;
    let mut events = Vec::new();
    if let Some(behavior) = effects::get(&instance.effect_id) {
        let ctx = EffectCtx::new(
            world,
            catalog,
            instance.source,
            instance.target,
            instance.id,
        );
        events.extend(behavior.on_expire(&ctx, &instance));
    }
    if let Some(actor) = world.actor_mut(target) {
        actor.effects.remove(instance_id);
    }
    rebuild_stats(world, catalog, target);
    events
}

/// Tick one due effect, following `EffectTickDueEvent` order.
pub fn tick(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    now: u64,
    target: i64,
    instance_id: EffectId,
) -> Vec<Event> {
    let Some(instance) = world
        .actor(target)
        .and_then(|actor| actor.effects.get(instance_id))
        .cloned()
    else {
        return Vec::new();
    };
    let Some(behavior) = effects::get(&instance.effect_id) else {
        return Vec::new();
    };
    let tick_due = instance.next_tick > 0 && instance.next_tick <= now;
    let time_expired = instance.expires_tick > 0 && instance.expires_tick <= now;
    if !tick_due {
        if time_expired || behavior.is_expired(&instance, now) {
            return remove(world, catalog, target, instance_id, EffectRemoval::Expired);
        }
        return Vec::new();
    }

    let ctx = EffectCtx::new(
        world,
        catalog,
        instance.source,
        instance.target,
        instance.id,
    );
    let mut live = instance.clone();
    let mut events = behavior.on_tick(&ctx, &mut live);
    if let Some(actor) = world.actor_mut(target)
        && let Some(current) = actor.effects.get_mut(instance_id)
    {
        current.stacks = live.stacks;
        current.absorbed = live.absorbed;
        current.values = live.values.clone();
    }
    if let Some(current) = world
        .actor(target)
        .and_then(|actor| actor.effects.get(instance_id))
        .cloned()
    {
        if current.expires_tick != 0 && current.expires_tick <= now
            || behavior.is_expired(&current, now)
        {
            events.extend(remove(
                world,
                catalog,
                target,
                instance_id,
                EffectRemoval::Expired,
            ));
            return events;
        }
        if current.consume_trigger == ConsumeTrigger::OnTick {
            let remaining = current.stacks.saturating_sub(1);
            if let Some(actor) = world.actor_mut(target)
                && let Some(live) = actor.effects.get_mut(instance_id)
            {
                live.stacks = remaining;
            }
            if remaining <= 0 {
                let mut expired = current;
                expired.stacks = remaining;
                let ctx =
                    EffectCtx::new(world, catalog, expired.source, expired.target, expired.id);
                events.extend(behavior.on_expire(&ctx, &expired));
                if let Some(actor) = world.actor_mut(target) {
                    actor.effects.remove(instance_id);
                }
                rebuild_stats(world, catalog, target);
                return events;
            }
        }
        if current.period_ticks > 0 {
            let next_tick = now.saturating_add(current.period_ticks);
            if let Some(actor) = world.actor_mut(target)
                && let Some(live) = actor.effects.get_mut(instance_id)
            {
                live.next_tick = next_tick;
            }
        }
    }
    rebuild_stats(world, catalog, target);
    events
}

/// Consume one stack from every active effect whose behavior asks for this
/// trigger. Java calls `onExpire` only when the last stack is consumed.
pub fn consume(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
    trigger: ConsumeTrigger,
) -> Vec<Event> {
    consume_except(world, catalog, actor_id, trigger, &[])
}

/// Consume matching effects except ids the running ability reads first.
pub fn consume_except(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
    trigger: ConsumeTrigger,
    preserved: &[&str],
) -> Vec<Event> {
    if trigger == ConsumeTrigger::None {
        return Vec::new();
    }
    consume_matching(world, catalog, actor_id, |effect| {
        !preserved.contains(&effect.effect_id.as_str())
            && effects::get(&effect.effect_id)
                .is_some_and(|behavior| behavior.consume_trigger() == trigger)
    })
}

/// Consume one stack from every matching effect, in container order.
pub fn consume_matching(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
    mut predicate: impl FnMut(&EffectInstance) -> bool,
) -> Vec<Event> {
    // Java keeps normal effects and equipment effects in separate containers
    // and consumes the full normal container before the equipment one.
    let ids: Vec<u64> = world
        .actor(actor_id)
        .map(|actor| {
            let entries = actor.effects.entries();
            let mut ids = Vec::new();
            for effect in entries.iter().filter(|effect| !effect.carrier) {
                if predicate(effect) {
                    ids.push(effect.id);
                }
            }
            for effect in entries.iter().filter(|effect| effect.carrier) {
                if predicate(effect) {
                    ids.push(effect.id);
                }
            }
            ids
        })
        .unwrap_or_default();
    let mut events = Vec::new();
    for id in ids {
        events.extend(consume_instance(world, catalog, actor_id, id).1);
    }
    events
}

/// Consume one stack from the first matching effect and return the consumed
/// instance for reading its values or follow-up events. Normal effects are
/// checked before equipment effects, matching Java `consumeFirstMatching`.
pub fn consume_first_matching(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
    predicate: impl Fn(&EffectInstance) -> bool,
) -> (Option<EffectInstance>, Vec<Event>) {
    let id = world.actor(actor_id).and_then(|actor| {
        let entries = actor.effects.entries();
        let mut found = entries
            .iter()
            .filter(|effect| !effect.carrier)
            .find(|effect| predicate(effect))
            .map(|effect| effect.id);
        if found.is_none() {
            found = entries
                .iter()
                .filter(|effect| effect.carrier)
                .find(|effect| predicate(effect))
                .map(|effect| effect.id);
        }
        found
    });
    let Some(id) = id else {
        return (None, Vec::new());
    };
    consume_instance(world, catalog, actor_id, id)
}

fn consume_instance(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
    id: u64,
) -> (Option<EffectInstance>, Vec<Event>) {
    let Some(original) = world
        .actor(actor_id)
        .and_then(|actor| actor.effects.get(id))
        .cloned()
    else {
        return (None, Vec::new());
    };
    let Some(behavior) = effects::get(&original.effect_id) else {
        return (None, Vec::new());
    };
    let remaining = original.stacks.saturating_sub(1);
    let mut expired = original.clone();
    expired.stacks = remaining;
    let mut events = Vec::new();
    if let Some(actor) = world.actor_mut(actor_id)
        && let Some(current) = actor.effects.get_mut(id)
    {
        current.stacks = remaining;
    }
    if remaining <= 0 {
        let ctx = EffectCtx::new(world, catalog, expired.source, expired.target, expired.id);
        events.extend(behavior.on_expire(&ctx, &expired));
        if let Some(actor) = world.actor_mut(actor_id) {
            actor.effects.remove(id);
        }
        events.push(Event::Combat(CombatEvent::EffectRemoved {
            target: actor_id,
            instance: id,
            reason: EffectRemoval::Depleted,
        }));
    }
    rebuild_stats(world, catalog, actor_id);
    (Some(expired), events)
}

/// Java `EffectRuntimeSupport.damageBonusPercent`.
pub fn damage_bonus_percent(effect: &EffectInstance) -> i32 {
    let percent = effect.value("damage_bonus_percent");
    if percent != 0 {
        return percent;
    }
    let multiplier = effect.value("damage_multiplier");
    if multiplier > 0 {
        (multiplier - 1) * 100
    } else {
        0
    }
}

/// Consume the one-shot effects that react when an attack or skill starts.
/// Conditional damage effects stay until the damage request consumes them.
pub fn consume_action_start(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    actor_id: i64,
) -> Vec<Event> {
    consume_matching(world, catalog, actor_id, |effect| {
        effects::get(&effect.effect_id)
            .is_some_and(|behavior| behavior.consume_trigger() == ConsumeTrigger::OnAttackOrSkill)
            && !effect.has_tag("conditional_damage")
    })
}

/// One trigger lookup on an actor with the hit details a plugin may read.
pub struct TriggerHit {
    pub trigger: Trigger,
    pub actor: i64,
    pub target: i64,
    pub loss: i32,
    pub raw: i32,
    pub hit: i32,
    pub total_hits: i32,
    pub final_request: bool,
    pub slot: u8,
    pub action_id: ActionId,
    pub ability_key: String,
}

impl TriggerHit {
    pub fn new(
        trigger: Trigger,
        actor: i64,
        target: i64,
        slot: u8,
        action_id: ActionId,
        ability_key: impl Into<String>,
    ) -> Self {
        Self {
            trigger,
            actor,
            target,
            loss: 0,
            raw: 0,
            hit: 0,
            total_hits: 0,
            final_request: false,
            slot,
            action_id,
            ability_key: ability_key.into(),
        }
    }

    pub fn with_damage(
        mut self,
        loss: i32,
        raw: i32,
        hit: i32,
        total_hits: i32,
        final_request: bool,
    ) -> Self {
        self.loss = loss;
        self.raw = raw;
        self.hit = hit;
        self.total_hits = total_hits;
        self.final_request = final_request;
        self
    }
}

/// Run every active effect on the trigger actor whose catalog trigger matches.
///
/// The effect instance keeps its own target. The trigger target is available
/// through `EffectCtx::target`, so a self-heal can call `heal_to`.
pub fn trigger_effects(
    world: &CombatWorld,
    catalog: &CombatCatalog,
    hit: &TriggerHit,
) -> Vec<Event> {
    let entries = world
        .actor(hit.actor)
        .map(|actor| actor.effects.entries().to_vec())
        .unwrap_or_default();
    let mut events = Vec::new();
    for effect in &entries {
        let Some(behavior) = effects::get(&effect.effect_id) else {
            continue;
        };
        if behavior.trigger() != Some(hit.trigger) {
            continue;
        };
        let ctx = EffectCtx::new(world, catalog, effect.source, hit.target, effect.id)
            .with_loss(hit.loss)
            .with_hit(
                hit.raw,
                hit.hit,
                hit.total_hits,
                hit.final_request,
                hit.slot,
            )
            .with_action(hit.action_id, &hit.ability_key);
        events.extend(behavior.on_trigger(&ctx, effect, hit.trigger));
    }
    events
}

/// Give a scheduled tick or expiry event a stable name for logs.
pub fn due_event_name(event: &CombatEvent) -> &'static str {
    event.name()
}
