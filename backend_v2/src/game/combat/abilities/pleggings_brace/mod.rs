//! Pleggings brace tiers.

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
    let stacks = 56 + 24 * tier;
    let Some(definition) = ctx.catalog.effect("bulwark_shield") else {
        return Vec::new();
    };
    let apply = crate::game::combat::state::effect::EffectApply::from_definition(
        definition,
        ctx.actor,
        ctx.actor,
        tier,
        stacks,
    )
    .with_value("bulwark_initial_stacks", stacks);
    vec![Event::Combat(crate::events::CombatEvent::EffectApplyRequested {
        apply,
    })]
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
