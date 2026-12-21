//! Decisions for siltmaw.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Siltmaw;

impl MonsterBehavior for Siltmaw {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Siltmaw = Siltmaw;
