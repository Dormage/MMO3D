//! Decisions for khepra.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Khepra;

impl MonsterBehavior for Khepra {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Khepra = Khepra;
