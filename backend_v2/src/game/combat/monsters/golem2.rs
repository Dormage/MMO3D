//! Decisions for golem2.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Golem2;

impl MonsterBehavior for Golem2 {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Golem2 = Golem2;
