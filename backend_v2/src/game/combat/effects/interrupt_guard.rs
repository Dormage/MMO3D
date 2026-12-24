//! Interrupt Guard rejects hard control for its duration.

use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct InterruptGuard;

impl EffectBehavior for InterruptGuard {
    fn duration_ms(&self) -> i32 { 5_000 }

    fn blocks_interrupt(&self, _effect: &EffectInstance) -> bool {
        true
    }
}

pub static BEHAVIOR: InterruptGuard = InterruptGuard;
