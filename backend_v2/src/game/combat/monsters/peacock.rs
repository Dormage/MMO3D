//! Decisions for peacock.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Peacock;

impl MonsterBehavior for Peacock {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Peacock = Peacock;
