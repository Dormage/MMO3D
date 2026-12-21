//! Decisions for black_dragon_brood_frost.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct BlackDragonBroodFrost;

impl MonsterBehavior for BlackDragonBroodFrost {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: BlackDragonBroodFrost = BlackDragonBroodFrost;
