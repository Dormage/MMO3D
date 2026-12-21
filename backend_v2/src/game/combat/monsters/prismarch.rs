//! Decisions for prismarch.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Prismarch;

impl MonsterBehavior for Prismarch {
    fn nova_cast_key(&self) -> Option<&'static str> {
        Some("faultline_crown")
    }

    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Prismarch = Prismarch;
