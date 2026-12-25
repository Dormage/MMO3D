//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct VeilstitchSkillSpeedT1;

impl EffectBehavior for VeilstitchSkillSpeedT1 {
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
        3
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

pub static BEHAVIOR: VeilstitchSkillSpeedT1 = VeilstitchSkillSpeedT1;
