//! Aspis shield slam tiers.

pub mod t1;
pub mod t2;
pub mod t3;
pub mod t4;
pub mod t5;
pub mod t6;

use crate::events::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::abilities::attack::{self, AttackBehavior};
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

const KNOCKBACK_TILES: i32 = 3;
struct Hooks;

impl AttackBehavior for Hooks {
    fn after_requests(&self, ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {
        let Some(target) = ctx.target() else {
            return Vec::new();
        };
        let mut events = Vec::new();
        if let Some(origin) = ctx.position_of(ctx.actor) {
            events.push(Event::Combat(CombatEvent::KnockbackRequested {
                actor: target.id,
                origin,
                tiles: KNOCKBACK_TILES,
            }));
        }
        events.push(ctx.apply_effect("aspis_stun", tier));
        events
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
