//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct KiteGuard;

impl EffectBehavior for KiteGuard {
    fn duration_ms(&self) -> i32 {
        5000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        6
    }
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::Defense,
            StatPhase::Flat,
            6 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: KiteGuard = KiteGuard;
