//! Flurry tiers.

pub mod t1;
pub mod t2;
pub mod t3;
pub mod t4;
pub mod t5;
pub mod t6;

use crate::events::event::Event;
use crate::game::combat::abilities::attack::{self, AttackBehavior};
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::action::HitReport;
use crate::game::combat::state::action::Mitigation;
struct Hooks;

impl AttackBehavior for Hooks {
    fn after_requests(&self, ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {
        let mut events = Vec::new();
        if let Some(target) = ctx.target()
            && target.hp > 0
            && let Some(poison) = target
                .effects
                .find_by_source_and_key(ctx.actor, "poison_stack")
        {
            let stacks = poison.stacks;
            let damage_per_tick = poison.value("damage_amount_per_tick").max(1);
            let id = poison.id;
            let target_is_hero = target.is_hero();
            let source_is_hero = ctx.actor().is_some_and(|actor| actor.is_hero());
            let mitigation = if target_is_hero && source_is_hero {
                Mitigation::Piercing
            } else {
                Mitigation::Direct
            };
            let skip_revenge = target_is_hero && !source_is_hero;
            for index in 0..stacks {
                let mut spec = DamageSpec::fixed(damage_per_tick * (stacks - index));
                spec.mitigation = mitigation;
                spec.dot_source = true;
                spec.lifesteal = false;
                spec.hit = index + 1;
                spec.total_hits = stacks;
                spec.final_request = false;
                spec.tags.push("followup".to_string());
                if skip_revenge {
                    spec.tags.push("no_revenge".to_string());
                }
                events.push(ctx.damage_to(target.id, spec));
            }
            events.push(ctx.remove_effect(target.id, id));
        }
        events.push(ctx.apply_effect_self("flow", tier));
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
