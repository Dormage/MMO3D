//! Effect container operations shared by the event handlers.
//!
//! The container stores instances. These functions run the matching behavior
//! plugin, rebuild stat modifiers, and return events for the handler to queue.

use crate::content::combat::{CombatCatalog, Trigger};
use crate::events::combat::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::{self, EffectDecision};
use crate::game::combat::state::action::ActionId;
use crate::game::combat::state::effect::{ApplyOutcome, EffectApply, EffectId, EffectRemoval};
use crate::game::combat::state::world::CombatWorld;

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
    let target = incoming.target;
    let existing = world
        .actor(target)
        .map(|actor| actor.effects.entries().to_vec())
        .unwrap_or_default();
    let mut events = Vec::new();
    for effect in &existing {
        let Some(behavior) = effects::get(&effect.effect_id) else {
            continue;
        };
        let ctx = EffectCtx::new(world, catalog, effect.source, effect.target, effect.id);
        let (decision, produced) = behavior.modify_effect(&ctx, effect, &mut incoming);
        if decision == EffectDecision::Veto {
            return None;
        }
        events.extend(produced);
    }
    // Keep catalog metadata authoritative for fields an event builder may
    // have left at defaults.
    if incoming.duration_ticks == 0 {
        incoming.duration_ticks =
            crate::game::combat::core::time::duration_ticks(definition.duration_ms);
    }
    if incoming.period_ticks == 0 {
        incoming.period_ticks = crate::game::combat::core::time::period_ticks(definition.period_ms);
    }
    if definition.carrier {
        incoming.period_ticks = 0;
    }
    let mut next_id = world.alloc_effect_id();
    let outcome = world
        .actor_mut(target)?
        .effects
        .apply(incoming, now, &mut next_id);
    let instance_id = outcome.id();
    if !matches!(outcome, ApplyOutcome::Ignored(_))
        && let Some(instance) = world
            .actor(target)
            .and_then(|actor| actor.effects.get(instance_id))
            .cloned()
        && let Some(behavior) = effects::get(&instance.effect_id)
    {
        let ctx = EffectCtx::new(
            world,
            catalog,
            instance.source,
            instance.target,
            instance.id,
        );
        events.extend(behavior.on_apply(&ctx, &instance));
    }
    rebuild_stats(world, catalog, target);
    Some(Applied { outcome, events })
}

/// Remove one effect through a behavior hook. `Expired` runs `on_expire`;
/// every other reason runs `on_remove`.
pub fn remove(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    target: i64,
    instance: EffectId,
    reason: EffectRemoval,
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
        if reason == EffectRemoval::Expired {
            events.extend(behavior.on_expire(&ctx, &instance));
        } else {
            events.extend(behavior.on_remove(&ctx, &instance));
        }
    }
    if let Some(actor) = world.actor_mut(target) {
        actor.effects.remove(instance_id);
    }
    rebuild_stats(world, catalog, target);
    events
}

/// Tick one due effect. The caller has already checked the deadline.
pub fn tick(
    world: &mut CombatWorld,
    catalog: &CombatCatalog,
    now: u64,
    target: i64,
    instance: EffectId,
) -> Vec<Event> {
    let Some(instance) = world
        .actor(target)
        .and_then(|actor| actor.effects.get(instance))
        .cloned()
    else {
        return Vec::new();
    };
    if instance.next_tick == 0 || instance.next_tick > now {
        return Vec::new();
    }
    if let Some(actor) = world.actor_mut(target)
        && let Some(effect) = actor.effects.get_mut(instance.id)
    {
        effect.next_tick = if effect.period_ticks > 0 {
            now + effect.period_ticks
        } else {
            0
        };
    }
    let Some(behavior) = effects::get(&instance.effect_id) else {
        return Vec::new();
    };
    let ctx = EffectCtx::new(
        world,
        catalog,
        instance.source,
        instance.target,
        instance.id,
    );
    behavior.on_tick(&ctx, &instance)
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
        let Some(definition) = catalog.effect(&effect.effect_id) else {
            continue;
        };
        if definition.trigger != Some(hit.trigger) {
            continue;
        }
        let Some(behavior) = effects::get(&effect.effect_id) else {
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
