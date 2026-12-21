//! Decisions for mole.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Mole;

impl MonsterBehavior for Mole {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Mole = Mole;
