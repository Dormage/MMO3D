//! Decisions for cindermaw.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Cindermaw;

impl MonsterBehavior for Cindermaw {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Cindermaw = Cindermaw;
