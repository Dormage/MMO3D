//! Guard Cut tier 1.

use crate::events::event::Event;
use crate::game::combat::abilities::AbilityBehavior;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

pub struct GuardCutT1;

impl AbilityBehavior for GuardCutT1 {
    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        super::resolve(ctx, ctx.tier)
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {
        super::after_hit(ctx, ctx.tier, hit)
    }

    fn on_kill(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {
        super::on_kill(ctx, ctx.tier, hit)
    }
}
