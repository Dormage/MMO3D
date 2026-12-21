//! Decisions for kharoz.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Kharoz;

impl MonsterBehavior for Kharoz {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Kharoz = Kharoz;
