//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct LegBrace;

impl EffectBehavior for LegBrace {
    fn duration_ms(&self) -> i32 {
        5000
    }
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::Defense,
            StatPhase::Flat,
            25 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
        out.add(
            Stat::MoveSpeed,
            StatPhase::Flat,
            -10 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: LegBrace = LegBrace;
