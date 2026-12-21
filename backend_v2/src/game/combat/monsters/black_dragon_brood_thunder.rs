//! Decisions for black_dragon_brood_thunder.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct BlackDragonBroodThunder;

impl MonsterBehavior for BlackDragonBroodThunder {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: BlackDragonBroodThunder = BlackDragonBroodThunder;
