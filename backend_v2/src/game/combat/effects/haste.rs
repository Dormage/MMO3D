//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct Haste;

impl EffectBehavior for Haste {
    fn duration_ms(&self) -> i32 {
        5000
    }
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::MoveSpeed,
            StatPhase::Flat,
            20 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
        out.add(
            Stat::CombatSpeed,
            StatPhase::Flat,
            10 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: Haste = Haste;
