//! Decisions for piglet.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Piglet;

impl MonsterBehavior for Piglet {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Piglet = Piglet;
