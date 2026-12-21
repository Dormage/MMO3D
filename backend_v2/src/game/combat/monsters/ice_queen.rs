//! Decisions for ice_queen.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct IceQueen;

impl MonsterBehavior for IceQueen {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: IceQueen = IceQueen;
