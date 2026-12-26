//! Decisions for gloamstalker.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Gloamstalker;

impl MonsterBehavior for Gloamstalker {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Gloamstalker = Gloamstalker;
