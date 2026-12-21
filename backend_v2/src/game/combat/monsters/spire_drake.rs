//! Decisions for spire_drake.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct SpireDrake;

impl MonsterBehavior for SpireDrake {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: SpireDrake = SpireDrake;
