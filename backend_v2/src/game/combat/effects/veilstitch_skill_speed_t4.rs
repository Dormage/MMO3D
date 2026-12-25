//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct VeilstitchSkillSpeedT4;

impl EffectBehavior for VeilstitchSkillSpeedT4 {
    fn duration_ms(&self) -> i32 {
        2000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn stack_scope(&self) -> StackScope {
        StackScope::PerTarget
    }
    fn max_stacks(&self) -> i32 {
        6
    }
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        out.add(
            Stat::CombatSpeed,
            StatPhase::Flat,
            5 * effect.stacks,
            ModifierSource::Effect(effect.id),
        );
    }
}

pub static BEHAVIOR: VeilstitchSkillSpeedT4 = VeilstitchSkillSpeedT4;
