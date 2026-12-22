//! Small helpers shared by ability family files.

use crate::content::combat::StackScope;
use crate::events::event::Event;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::effect::EffectInstance;
use crate::game::combat::state::monster::MonsterMemory;

/// Stack counts used by self skills that scale with the item tier.
pub const TIER_STACKS: [i32; 7] = [0, 2, 3, 4, 5, 6, 8];

pub fn stacks(tier: i32) -> i32 {
    TIER_STACKS.get(tier.max(0) as usize).copied().unwrap_or(0)
}

/// The target's instance of an effect from this action's actor.
pub fn target_effect<'a>(ctx: &AbilityCtx<'a>, key: &str) -> Option<&'a EffectInstance> {
    ctx.target()?.effects.find_by_source_and_key(ctx.actor, key)
}

/// The target's first instance of an effect from any source.
pub fn target_any_effect<'a>(ctx: &AbilityCtx<'a>, key: &str) -> Option<&'a EffectInstance> {
    ctx.target()?.effects.find_by_key(key)
}

/// The actor's instance of one of its own effects.
pub fn self_effect<'a>(ctx: &AbilityCtx<'a>, key: &str) -> Option<&'a EffectInstance> {
    ctx.actor()?.effects.find_by_source_and_key(ctx.actor, key)
}

/// Sum of every instance of an effect on the target, regardless of source.
pub fn target_stacks(ctx: &AbilityCtx<'_>, key: &str) -> i32 {
    ctx.target().map_or(0, |target| {
        target
            .effects
            .entries()
            .iter()
            .filter(|effect| effect.effect_id == key)
            .map(|effect| effect.stacks)
            .sum()
    })
}

/// Remove every instance of an effect from the target and return the total
/// stack count that was removed.
pub fn remove_target_effect(ctx: &AbilityCtx<'_>, key: &str) -> (Vec<Event>, i32) {
    let Some(target) = ctx.target() else {
        return (Vec::new(), 0);
    };
    remove_effect_from(ctx, target.id, key)
}

/// Remove every instance of an effect from the actor and return the total
/// stack count that was removed.
pub fn remove_actor_effect(ctx: &AbilityCtx<'_>, key: &str) -> (Vec<Event>, i32) {
    remove_effect_from(ctx, ctx.actor, key)
}

fn remove_effect_from(ctx: &AbilityCtx<'_>, owner: i64, key: &str) -> (Vec<Event>, i32) {
    let Some(unit) = ctx.world.actor(owner) else {
        return (Vec::new(), 0);
    };
    let instances: Vec<(u64, i32)> = unit
        .effects
        .entries()
        .iter()
        .filter(|effect| effect.effect_id == key)
        .map(|effect| (effect.id, effect.stacks))
        .collect();
    let mut stacks = 0;
    let mut events = Vec::new();
    for (id, count) in instances {
        stacks += count;
        events.push(ctx.remove_effect(owner, id));
    }
    (events, stacks)
}

/// True when the target has any damage-absorbing shield.
pub fn shielded(ctx: &AbilityCtx<'_>) -> bool {
    ctx.target().is_some_and(|target| {
        target
            .effects
            .entries()
            .iter()
            .any(|effect| effect.is_shield())
    })
}

/// Reduce every shield by 35 percent, removing and reapplying the ones that
/// changed. The old runtime reduced shield stacks in place.
pub fn shatter_shields(ctx: &AbilityCtx<'_>) -> Vec<Event> {
    let Some(target) = ctx.target() else {
        return Vec::new();
    };
    let shields: Vec<(u64, String, i32, i32)> = target
        .effects
        .entries()
        .iter()
        .filter(|effect| effect.is_shield() && effect.stacks > 0)
        .map(|effect| {
            (
                effect.id,
                effect.effect_id.clone(),
                effect.tier,
                effect.stacks,
            )
        })
        .collect();
    let mut events = Vec::new();
    for (id, key, tier, stacks) in shields {
        let remaining = stacks - stacks * 35 / 100;
        if remaining == stacks {
            continue;
        }
        events.push(ctx.remove_effect(target.id, id));
        if remaining > 0 {
            events.push(ctx.apply_effect_to(target.id, &key, tier, remaining));
        }
    }
    events
}

/// Cleanse every per-source effect and every soft debuff from the actor.
pub fn cleanse_self(ctx: &AbilityCtx<'_>) -> Vec<Event> {
    let Some(actor) = ctx.actor() else {
        return Vec::new();
    };
    let instances: Vec<u64> = actor
        .effects
        .entries()
        .iter()
        .filter(|effect| {
            !effect.carrier
                && !effect.has_tag("passive")
                && (effect.scope == StackScope::PerSource || effect.has_tag("soft_debuff"))
        })
        .map(|effect| effect.id)
        .collect();
    instances
        .into_iter()
        .map(|id| ctx.remove_effect(ctx.actor, id))
        .collect()
}

/// Boss protection that stops life decay.
pub fn decays_blocked(ctx: &AbilityCtx<'_>) -> bool {
    let Some(target) = ctx.target() else {
        return false;
    };
    target.species() == Some("black_dragon")
        || target.memory.iter().any(|memory| {
            matches!(
                memory,
                MonsterMemory::Ward { .. }
                    | MonsterMemory::Seal { .. }
                    | MonsterMemory::Prison { .. }
            )
        })
}
