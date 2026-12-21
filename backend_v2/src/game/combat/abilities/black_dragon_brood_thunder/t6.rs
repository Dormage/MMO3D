//! Black dragon brood thunder tier 6.

use crate::events::event::Event;
use crate::game::combat::abilities::AbilityBehavior;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

pub struct BlackDragonBroodThunderT6;

impl AbilityBehavior for BlackDragonBroodThunderT6 {
    fn validate(&self, view: &AbilityCtx<'_>) -> Result<(), String> {
        super::validate(view, view.tier)
    }

    fn before_resolve(&self, ctx: &AbilityCtx<'_>) -> Result<Vec<Event>, String> {
        super::before_resolve(ctx, ctx.tier)
    }

    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        super::resolve(ctx, ctx.tier)
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {
        super::after_hit(ctx, ctx.tier, hit)
    }

    fn on_kill(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {
        super::on_kill(ctx, ctx.tier, hit)
    }

    fn after_use(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        super::after_use(ctx, ctx.tier)
    }
}
