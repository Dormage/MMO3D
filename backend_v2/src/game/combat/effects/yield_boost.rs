//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct YieldBoost;

impl EffectBehavior for YieldBoost {
    fn duration_ms(&self) -> i32 {
        15000
    }
}

pub static BEHAVIOR: YieldBoost = YieldBoost;
