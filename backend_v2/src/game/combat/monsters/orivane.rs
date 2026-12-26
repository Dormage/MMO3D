//! Decisions for orivane.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Orivane;

impl MonsterBehavior for Orivane {
    fn nova_cast_key(&self) -> Option<&'static str> {
        Some("lantern_corona")
    }

    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Orivane = Orivane;
