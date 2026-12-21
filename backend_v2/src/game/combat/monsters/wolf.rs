//! Decisions for wolf.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Wolf;

impl MonsterBehavior for Wolf {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Wolf = Wolf;
