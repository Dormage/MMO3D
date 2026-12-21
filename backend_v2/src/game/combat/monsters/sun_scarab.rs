//! Decisions for sun_scarab.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct SunScarab;

impl MonsterBehavior for SunScarab {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: SunScarab = SunScarab;
