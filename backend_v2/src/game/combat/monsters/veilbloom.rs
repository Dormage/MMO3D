//! Decisions for veilbloom.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Veilbloom;

impl MonsterBehavior for Veilbloom {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Veilbloom = Veilbloom;
