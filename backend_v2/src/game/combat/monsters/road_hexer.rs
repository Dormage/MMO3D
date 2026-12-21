//! Decisions for road_hexer.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct RoadHexer;

impl MonsterBehavior for RoadHexer {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: RoadHexer = RoadHexer;
