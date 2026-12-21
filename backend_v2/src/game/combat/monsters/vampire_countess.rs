//! Decisions for vampire_countess.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct VampireCountess;

impl MonsterBehavior for VampireCountess {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: VampireCountess = VampireCountess;
