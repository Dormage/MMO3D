//! Decisions for cinderclasp.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Cinderclasp;

impl MonsterBehavior for Cinderclasp {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Cinderclasp = Cinderclasp;
