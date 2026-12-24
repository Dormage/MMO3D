//! Plate chestplate guardian tiers.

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

const SHIELD_BASE_BY_TIER: [i32; 6] = [25, 30, 35, 40, 45, 50];
const SHIELD_DEFENSE_MULTIPLIER_TENTHS_BY_TIER: [i32; 6] = [15, 18, 21, 24, 27, 30];

pub fn resolve(ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {
    let index = (tier - 1).clamp(0, 5) as usize;
    vec![
        ctx.apply_effect_values_to(
            ctx.actor,
            "guardian_shield",
            tier,
            1,
            &[
                ("shield_base", SHIELD_BASE_BY_TIER[index]),
                (
                    "shield_defense_multiplier_tenths",
                    SHIELD_DEFENSE_MULTIPLIER_TENTHS_BY_TIER[index],
                ),
            ],
        ),
        ctx.apply_effect_self("interrupt_guard", tier),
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
