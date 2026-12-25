//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct HuntersSight;

impl EffectBehavior for HuntersSight {
    fn duration_ms(&self) -> i32 {
        5000
    }
}

pub static BEHAVIOR: HuntersSight = HuntersSight;
