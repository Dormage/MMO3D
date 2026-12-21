//! Decisions for bee.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Bee;

impl MonsterBehavior for Bee {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Bee = Bee;
