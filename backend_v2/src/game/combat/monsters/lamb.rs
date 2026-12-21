//! Decisions for lamb.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Lamb;

impl MonsterBehavior for Lamb {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Lamb = Lamb;
