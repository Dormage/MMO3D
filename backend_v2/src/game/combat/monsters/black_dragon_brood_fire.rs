//! Decisions for black_dragon_brood_fire.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct BlackDragonBroodFire;

impl MonsterBehavior for BlackDragonBroodFire {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: BlackDragonBroodFire = BlackDragonBroodFire;
