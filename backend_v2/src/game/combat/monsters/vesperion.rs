//! Decisions for vesperion.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Vesperion;

impl MonsterBehavior for Vesperion {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Vesperion = Vesperion;
