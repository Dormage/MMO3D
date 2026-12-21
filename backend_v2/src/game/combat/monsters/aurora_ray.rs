//! Decisions for aurora_ray.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct AuroraRay;

impl MonsterBehavior for AuroraRay {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: AuroraRay = AuroraRay;
