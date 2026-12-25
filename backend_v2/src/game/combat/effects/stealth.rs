//! Stealth consumes on an attack or skill. The visibility event is emitted by
//! the effect container when this behavior applies or expires.

use crate::content::combat::ConsumeTrigger;
use crate::game::combat::effects::EffectBehavior;

pub struct Stealth;

impl EffectBehavior for Stealth {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnAttackOrSkill
    }
}

pub static BEHAVIOR: Stealth = Stealth;
