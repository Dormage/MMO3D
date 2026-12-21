//! Decisions for mire_harrower.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct MireHarrower;

impl MonsterBehavior for MireHarrower {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: MireHarrower = MireHarrower;
