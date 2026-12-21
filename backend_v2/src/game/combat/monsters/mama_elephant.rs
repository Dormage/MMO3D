//! Decisions for mama_elephant.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct MamaElephant;

impl MonsterBehavior for MamaElephant {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: MamaElephant = MamaElephant;
