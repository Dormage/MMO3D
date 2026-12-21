//! Decisions for glass_stinger.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct GlassStinger;

impl MonsterBehavior for GlassStinger {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: GlassStinger = GlassStinger;
