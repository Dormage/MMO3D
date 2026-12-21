//! Decisions for crystal_serpent.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct CrystalSerpent;

impl MonsterBehavior for CrystalSerpent {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: CrystalSerpent = CrystalSerpent;
