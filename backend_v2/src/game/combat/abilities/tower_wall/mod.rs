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
    let has_wall = ctx
        .actor()
        .is_some_and(|actor| actor.effects.find_by_key("tower_wall").is_some());
    let defense = ctx
        .actor()
        .map_or(0, |actor| actor.defense() + if has_wall { 0 } else { 30 });
    vec![
        ctx.apply_effect_self("tower_wall", tier),
        ctx.apply_effect_to(ctx.actor, "tower_bubble", tier, 40 + 2 * defense),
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
