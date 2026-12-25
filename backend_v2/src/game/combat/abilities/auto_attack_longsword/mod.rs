//! Longsword automatic attack tiers.

pub mod t1;
pub mod t2;
pub mod t3;
pub mod t4;
pub mod t5;
pub mod t6;

use crate::events::event::Event;
use crate::game::combat::abilities::attack::{self, AttackBehavior};
use crate::game::combat::abilities::common;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

struct Hooks;

impl AttackBehavior for Hooks {
    fn modify_power(&self, ctx: &AbilityCtx<'_>, tier: i32, power: &mut f64) -> Vec<Event> {
        if ctx.slot == 0
            && common::self_effect(ctx, "measured_swing").is_some_and(|effect| effect.stacks >= 2)
        {
            *power += 3.0 * f64::from(tier);
        }
        Vec::new()
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, tier: i32, _hit: &HitReport) -> Vec<Event> {
        if ctx.slot != 0 {
            return Vec::new();
        }
        let current =
            common::self_effect(ctx, "measured_swing").map(|effect| (effect.id, effect.stacks));
        if current.is_some_and(|(_, stacks)| stacks >= 2) {
            let mut events = Vec::new();
            if let Some((id, _)) = current {
                events.push(ctx.remove_effect(ctx.actor, id));
            }
            events.push(ctx.apply_effect_self("execution_window", tier));
            return events;
        }
        vec![ctx.apply_effect_self("measured_swing", tier)]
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
