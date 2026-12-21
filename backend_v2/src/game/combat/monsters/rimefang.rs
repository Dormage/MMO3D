//! Decisions for rimefang.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Rimefang;

impl MonsterBehavior for Rimefang {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Rimefang = Rimefang;
