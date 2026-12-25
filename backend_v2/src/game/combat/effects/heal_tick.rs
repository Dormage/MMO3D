//! Healing over time effects.

use crate::content::combat::StackPolicy;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::{EffectApply, EffectInstance};

pub struct DruidRegen;

impl EffectBehavior for DruidRegen {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("healing_amount_per_tick", 6)]
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let healing = effect.value("healing_amount_per_tick") * effect.stacks;
        if healing <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(effect.target, healing)]
    }
}

pub struct Rejuvenation;

impl EffectBehavior for Rejuvenation {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let Some(source) = ctx.source() else {
            return Vec::new();
        };
        let healing = (4 + (0.5 * source.skill_power() as f64) as i32) * effect.stacks;
        if healing <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(effect.target, healing)]
    }
}

pub struct TouchOfNature;

impl EffectBehavior for TouchOfNature {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        50
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let healing = 5 * effect.stacks;
        if healing <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(effect.target, healing)]
    }
}

pub struct MossboundHeal;

impl EffectBehavior for MossboundHeal {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("heal_percent_of_max_hp", 10)]
    }

    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let pct = incoming.value("heal_percent_of_max_hp");
        if pct <= 0 {
            return Vec::new();
        }
        let max_hp = ctx
            .actor(incoming.target)
            .map_or(100, |target| target.max_hp());
        let healing = max_hp * pct / 100;
        if healing <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(incoming.target, healing)]
    }
}

pub static DRUID_REGEN: DruidRegen = DruidRegen;
pub static REJUVENATION: Rejuvenation = Rejuvenation;
pub static TOUCH_OF_NATURE: TouchOfNature = TouchOfNature;
pub static MOSSBOUND_HEAL: MossboundHeal = MossboundHeal;
