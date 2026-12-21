//! Decisions for papa_elephant.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct PapaElephant;

impl MonsterBehavior for PapaElephant {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: PapaElephant = PapaElephant;
