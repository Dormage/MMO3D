//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

const DEFAULTS: &[(&str, i32)] = &[("damage_bonus_flat", 5)];

pub struct ExecutionWindow;

impl EffectBehavior for ExecutionWindow {
    fn duration_ms(&self) -> i32 {
        2500
    }
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnWeaponSkill
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        DEFAULTS
    }
}

pub static BEHAVIOR: ExecutionWindow = ExecutionWindow;
