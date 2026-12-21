//! Decisions for veyl.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Veyl;

impl MonsterBehavior for Veyl {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Veyl = Veyl;
