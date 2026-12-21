//! Decisions for giltwatch.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Giltwatch;

impl MonsterBehavior for Giltwatch {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Giltwatch = Giltwatch;
