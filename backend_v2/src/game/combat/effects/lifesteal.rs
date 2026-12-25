//! Lifesteal is an effect lookup rather than a character stat.

use crate::content::combat::StackPolicy;
use crate::game::combat::effects::EffectBehavior;

pub struct Lifesteal;

impl EffectBehavior for Lifesteal {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        8
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("lifesteal_percent_per_stack", 5)]
    }
}

pub static BEHAVIOR: Lifesteal = Lifesteal;
