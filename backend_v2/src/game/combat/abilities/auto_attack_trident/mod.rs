//! Trident automatic attack tiers.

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
    fn modify_power(&self, ctx: &AbilityCtx<'_>, _tier: i32, power: &mut f64) -> Vec<Event> {
        if ctx.slot == 0 {
            *power = attack::gap_scale(*power, attack::gap(ctx));
        }
        Vec::new()
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, tier: i32, _hit: &HitReport) -> Vec<Event> {
        if ctx.slot != 0 {
            return Vec::new();
        }
        vec![ctx.apply_effect("trident_slow", tier)]
    }

    fn hits(&self, ctx: &AbilityCtx<'_>, _tier: i32) -> i32 {
        if ctx.slot == 0 { 3 } else { 1 }
    }

    fn triggers_attack_passives(&self, _ctx: &AbilityCtx<'_>, _tier: i32, index: i32) -> bool {
        index == 0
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
