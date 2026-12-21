//! Decisions for cloudhart.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Cloudhart;

impl MonsterBehavior for Cloudhart {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Cloudhart = Cloudhart;
