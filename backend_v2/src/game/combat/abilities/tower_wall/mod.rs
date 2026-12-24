//! Tower wall tiers.

pub mod t1;
pub mod t2;
pub mod t3;
pub mod t4;
pub mod t5;
pub mod t6;

use crate::events::event::Event;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

pub fn validate(_ctx: &AbilityCtx<'_>, _tier: i32) -> Result<(), String> {
    Ok(())
}

pub fn before_resolve(_ctx: &AbilityCtx<'_>, _tier: i32) -> Result<Vec<Event>, String> {
    Ok(Vec::new())
}

pub fn resolve(ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {
    vec![
        ctx.apply_effect_self("tower_wall", tier),
        ctx.apply_effect_self("tower_bubble", tier),
        ctx.apply_effect_self("wall_slow", tier),
        ctx.apply_effect_self("displacement_immune", tier),
    ]
}

pub fn after_hit(_ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {
    Vec::new()
}

pub fn on_kill(_ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {
    Vec::new()
}

pub fn after_use(_ctx: &AbilityCtx<'_>, _tier: i32) -> Vec<Event> {
    Vec::new()
}
