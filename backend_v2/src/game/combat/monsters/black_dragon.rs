//! Decisions for black_dragon.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct BlackDragon;

impl MonsterBehavior for BlackDragon {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: BlackDragon = BlackDragon;
