//! Decisions for sirocco.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Sirocco;

impl MonsterBehavior for Sirocco {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Sirocco = Sirocco;
