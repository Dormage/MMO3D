//! Counter Strike adds damage to the next attack or skill and is consumed by it.

use crate::content::combat::ConsumeTrigger;
use crate::game::combat::effects::EffectBehavior;

pub struct CounterStrike;

impl EffectBehavior for CounterStrike {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnAttackOrSkill
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("damage_bonus_percent", 200)]
    }
}

pub static BEHAVIOR: CounterStrike = CounterStrike;
