//! Decisions for dune_reaver.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct DuneReaver;

impl MonsterBehavior for DuneReaver {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: DuneReaver = DuneReaver;
