//! Decisions for gloomfang.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Gloomfang;

impl MonsterBehavior for Gloomfang {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Gloomfang = Gloomfang;
