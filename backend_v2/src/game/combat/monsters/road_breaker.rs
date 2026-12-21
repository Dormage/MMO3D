//! Decisions for road_breaker.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct RoadBreaker;

impl MonsterBehavior for RoadBreaker {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: RoadBreaker = RoadBreaker;
