//! Decisions for deer.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Deer;

impl MonsterBehavior for Deer {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Deer = Deer;
