//! Patch Up shield. The ability supplies the initial absorb stacks.

use crate::content::combat::StackPolicy;
use crate::game::combat::effects::EffectBehavior;

pub struct PatchUpShield;

impl EffectBehavior for PatchUpShield {
    fn duration_ms(&self) -> i32 {
        7_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        1_000
    }
    fn is_shield(&self) -> bool {
        true
    }
}

pub static BEHAVIOR: PatchUpShield = PatchUpShield;
