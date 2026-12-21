//! Guard Cut reduces defense by three per stack.

use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::state::effect::EffectInstance;

pub struct GuardCut;

impl crate::game::combat::effects::EffectBehavior for GuardCut {
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::Defense,
            StatPhase::Flat,
            -3 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: GuardCut = GuardCut;
