//! Decisions for knellwing.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Knellwing;

impl MonsterBehavior for Knellwing {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Knellwing = Knellwing;
