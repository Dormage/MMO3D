//! Longsword automatic attack tiers.

pub mod t1;
pub mod t2;
pub mod t3;
pub mod t4;
pub mod t5;
pub mod t6;

use crate::events::event::Event;
use crate::game::combat::abilities::attack::{self, AttackBehavior};
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

struct Hooks;

impl AttackBehavior for Hooks {
    fn modify_power(&self, ctx: &AbilityCtx<'_>, tier: i32, power: &mut f64) -> Vec<Event> {
        if ctx
            .actor()
            .and_then(|actor| actor.effects.find_by_key("measured_swing"))
            .is_some_and(|effect| effect.stacks >= 2)
        {
            *power += 3.0 * f64::from(tier);
        }
        Vec::new()
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, tier: i32, _hit: &HitReport) -> Vec<Event> {
        let current = ctx
            .actor()
            .and_then(|actor| actor.effects.find_by_key("measured_swing"));
        let stacks = current.map_or(0, |effect| effect.stacks);
        let mut events = vec![ctx.apply_effect_self("measured_swing", tier)];
        if stacks >= 2 {
            if let Some(effect) = current {
                events.push(ctx.remove_effect(ctx.actor, effect.id));
            }
            events.push(ctx.apply_effect_self("execution_window", tier));
        }
        events
    }
}

static HOOKS: Hooks = Hooks;

pub fn resolve(ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {
    attack::resolve(ctx, tier, &HOOKS)
}

pub fn after_hit(ctx: &AbilityCtx<'_>, tier: i32, hit: &HitReport) -> Vec<Event> {
    attack::after_hit(ctx, tier, hit, &HOOKS)
}

pub fn on_kill(ctx: &AbilityCtx<'_>, tier: i32, hit: &HitReport) -> Vec<Event> {
    attack::on_kill(ctx, tier, hit, &HOOKS)
}

pub fn validate(_ctx: &AbilityCtx<'_>, _tier: i32) -> Result<(), String> {
    Ok(())
}

pub fn before_resolve(_ctx: &AbilityCtx<'_>, _tier: i32) -> Result<Vec<Event>, String> {
    Ok(Vec::new())
}

pub fn after_use(_ctx: &AbilityCtx<'_>, _tier: i32) -> Vec<Event> {
    Vec::new()
}
