//! Effect behavior and constants for this effect.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

const DEFAULTS: &[(&str, i32)] = &[("damage_bonus_flat", 3)];

pub struct SteadyShot;

impl EffectBehavior for SteadyShot {
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnAttack
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        DEFAULTS
    }
}

pub static BEHAVIOR: SteadyShot = SteadyShot;
