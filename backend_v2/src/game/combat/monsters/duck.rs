//! Decisions for duck.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Duck;

impl MonsterBehavior for Duck {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Duck = Duck;
