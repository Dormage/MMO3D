//! Decisions for aetherling.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Aetherling;

impl MonsterBehavior for Aetherling {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Aetherling = Aetherling;
