//! Decisions for eclipse_seraph.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct EclipseSeraph;

impl MonsterBehavior for EclipseSeraph {
    fn nova_cast_key(&self) -> Option<&'static str> {
        Some("crown_of_totality")
    }

    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: EclipseSeraph = EclipseSeraph;
