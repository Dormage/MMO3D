//! Bonk tiers.

pub mod t1;
pub mod t2;
pub mod t3;
pub mod t4;
pub mod t5;
pub mod t6;

use crate::events::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::abilities::attack::{self, AttackBehavior};
use crate::game::combat::abilities::common;
use crate::game::combat::core::actions;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;
struct Hooks;

impl AttackBehavior for Hooks {
    fn modify_power(&self, ctx: &AbilityCtx<'_>, tier: i32, _power: &mut f64) -> Vec<Event> {
        let Some(target) = ctx.target() else {
            return Vec::new();
        };
        if !target.is_hero() {
            return Vec::new();
        }
        let has_rattled = common::target_effect(ctx, "rattled").is_some();
        let active_cast = actions::active_cast(target, ctx.now).map(|action| action.id);
        let mut events = Vec::new();
        if active_cast.is_some() {
            if let Some(action_id) = active_cast {
                events.push(Event::Combat(CombatEvent::ActionInterrupted {
                    actor: target.id,
                    action_id,
                    reason: "bonk".to_string(),
                }));
            }
            if has_rattled {
                events.extend(common::remove_target_effect(ctx, "rattled").0);
            }
            events.push(ctx.apply_effect_with_duration_to(
                target.id,
                "bonk_stun",
                tier,
                1,
                (tier.min(5) * 100) as u64,
            ));
            events.push(ctx.apply_effect("silenced", tier));
        } else if has_rattled {
            events.extend(common::remove_target_effect(ctx, "rattled").0);
            events.push(ctx.apply_effect_with_duration_to(
                target.id,
                "bonk_stun",
                tier,
                1,
                (tier.min(5) * 100) as u64,
            ));
        }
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
