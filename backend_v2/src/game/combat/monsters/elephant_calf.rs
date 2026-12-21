//! Decisions for elephant_calf.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct ElephantCalf;

impl MonsterBehavior for ElephantCalf {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: ElephantCalf = ElephantCalf;
