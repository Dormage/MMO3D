//! Decisions for maw_of_dust.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct MawOfDust;

impl MonsterBehavior for MawOfDust {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: MawOfDust = MawOfDust;
