//! Decisions for bear.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Bear;

impl MonsterBehavior for Bear {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Bear = Bear;
