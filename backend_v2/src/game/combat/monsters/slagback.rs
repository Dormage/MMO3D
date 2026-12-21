//! Decisions for slagback.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Slagback;

impl MonsterBehavior for Slagback {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Slagback = Slagback;
