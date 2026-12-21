//! Guard Cut tier 1.

use crate::events::event::Event;
use crate::game::combat::abilities::{AbilityBehavior, auto_attack};
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

pub struct GuardCutT1;

impl AbilityBehavior for GuardCutT1 {
    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        auto_attack::attack(ctx)
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, _hit: &HitReport) -> Vec<Event> {
        vec![ctx.apply_effect("guard_cut", ctx.tier)]
    }
}
