//! Decisions for crystal_crocodile.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct CrystalCrocodile;

impl MonsterBehavior for CrystalCrocodile {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: CrystalCrocodile = CrystalCrocodile;
