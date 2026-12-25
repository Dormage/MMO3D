//! Ramp Run gains a movement speed stack every half second.

use crate::content::combat::StackPolicy;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct RampRun;

impl EffectBehavior for RampRun {
    fn duration_ms(&self) -> i32 {
        10_000
    }
    fn tick_interval_ms(&self) -> i32 {
        500
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::RefreshDuration
    }
    fn max_stacks(&self) -> i32 {
        12
    }

    fn on_tick(&self, _ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        effect.stacks = (effect.stacks + 1).min(12);
        Vec::new()
    }

    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::MoveSpeed,
            StatPhase::Flat,
            5 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: RampRun = RampRun;
