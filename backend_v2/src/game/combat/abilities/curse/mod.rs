//! Curse tiers.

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

const STACKS_BY_TIER: [i32; 6] = [4, 6, 8, 10, 12, 14];
const ATTACK_POWER_SCALE_BY_TIER: [i32; 6] = [10, 15, 20, 25, 30, 35];

struct Hooks;

impl AttackBehavior for Hooks {
    fn modify_power(&self, ctx: &AbilityCtx<'_>, tier: i32, power: &mut f64) -> Vec<Event> {
        if ctx.slot != 0 {
            return Vec::new();
        }
        *power = 0.0;
        let target = ctx.target.unwrap_or(ctx.actor);
        let index = (tier - 1).clamp(0, 5) as usize;
        let mut events = vec![ctx.apply_effect_values_to(
            target,
            "curse_dot",
            tier,
            STACKS_BY_TIER[index],
            &[(
                "attack_power_scale_percent",
                ATTACK_POWER_SCALE_BY_TIER[index],
            )],
        )];
        if ctx.target().is_some_and(|target| target.is_monster()) {
            events.push(Event::Combat(CombatEvent::RaidRecordAttacker {
                source: ctx.actor,
                target,
            }));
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
