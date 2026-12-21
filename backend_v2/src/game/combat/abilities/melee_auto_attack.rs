//! Tierless fallback basic attack for actors without an equipped weapon.

use crate::events::event::Event;
use crate::game::combat::abilities::AbilityBehavior;
use crate::game::combat::abilities::attack::{self, AttackBehavior};
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

struct Hooks;

impl AttackBehavior for Hooks {}

static HOOKS: Hooks = Hooks;

pub struct MeleeAutoAttack;

impl AbilityBehavior for MeleeAutoAttack {
    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        attack::resolve(ctx, 0, &HOOKS)
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {
        attack::after_hit(ctx, 0, hit, &HOOKS)
    }

    fn on_kill(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {
        attack::on_kill(ctx, 0, hit, &HOOKS)
    }

    fn after_use(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        let _ = ctx;
        Vec::new()
    }
}
