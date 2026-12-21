//! Decisions for golem3.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Golem3;

impl MonsterBehavior for Golem3 {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Golem3 = Golem3;
