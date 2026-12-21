//! Decisions for golem1.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Golem1;

impl MonsterBehavior for Golem1 {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Golem1 = Golem1;
