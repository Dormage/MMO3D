//! Iron Will CC Guard halves one hard control effect before it is applied.

use crate::game::combat::effects::EffectBehavior;

pub struct IronWillCcGuard;

impl EffectBehavior for IronWillCcGuard {
    fn duration_ms(&self) -> i32 {
        5_000
    }
}

pub static BEHAVIOR: IronWillCcGuard = IronWillCcGuard;
