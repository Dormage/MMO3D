//! Round bash tiers.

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

const DAMAGE_REDUCTION_BY_TIER: [i32; 6] = [65, 68, 71, 74, 77, 80];
const COUNTER_BONUS_BY_TIER: [i32; 6] = [200, 220, 240, 260, 280, 300];

pub fn resolve(ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {
    let index = (tier - 1).clamp(0, 5) as usize;
    vec![ctx.apply_effect_values_to(
        ctx.actor,
        "timed_block",
        tier,
        1,
        &[
            ("damage_bonus_percent", -DAMAGE_REDUCTION_BY_TIER[index]),
            (
                "counter_damage_bonus_percent",
                COUNTER_BONUS_BY_TIER[index],
            ),
        ],
    )]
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
