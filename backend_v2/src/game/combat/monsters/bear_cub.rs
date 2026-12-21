//! Decisions for bear_cub.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct BearCub;

impl MonsterBehavior for BearCub {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: BearCub = BearCub;
