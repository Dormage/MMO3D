//! Decisions for eclipse_seraph.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct EclipseSeraph;

impl MonsterBehavior for EclipseSeraph {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: EclipseSeraph = EclipseSeraph;
