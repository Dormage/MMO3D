//! Timed Block reduces the next hit taken and prepares a stronger counter.

use crate::content::combat::ConsumeTrigger;
use crate::game::combat::effects::EffectBehavior;

pub struct TimedBlock;

impl EffectBehavior for TimedBlock {
    fn duration_ms(&self) -> i32 {
        1_200
    }
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnHitTaken
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[
            ("damage_bonus_percent", -65),
            ("counter_damage_bonus_percent", 200),
        ]
    }
}

pub static BEHAVIOR: TimedBlock = TimedBlock;
