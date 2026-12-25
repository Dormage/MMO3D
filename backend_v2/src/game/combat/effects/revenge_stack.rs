//! Revenge adds attack power per stack. Hits add the stored stacks_per_hit value.

use crate::content::combat::StackPolicy;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct RevengeStack;

impl EffectBehavior for RevengeStack {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        50
    }

    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::AttackPower,
            StatPhase::Flat,
            2 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: RevengeStack = RevengeStack;
