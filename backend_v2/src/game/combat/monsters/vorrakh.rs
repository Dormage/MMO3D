//! Decisions for vorrakh.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Vorrakh;

impl MonsterBehavior for Vorrakh {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Vorrakh = Vorrakh;
