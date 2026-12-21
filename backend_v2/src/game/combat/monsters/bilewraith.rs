//! Decisions for bilewraith.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Bilewraith;

impl MonsterBehavior for Bilewraith {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Bilewraith = Bilewraith;
