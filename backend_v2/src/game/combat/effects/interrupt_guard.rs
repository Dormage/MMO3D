//! Interrupt Guard rejects hard control for its duration.

use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct InterruptGuard;

impl EffectBehavior for InterruptGuard {
    fn duration_ms(&self) -> i32 {
        5_000
    }
}

pub static BEHAVIOR: InterruptGuard = InterruptGuard;
