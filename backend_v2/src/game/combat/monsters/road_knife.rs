//! Decisions for road_knife.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct RoadKnife;

impl MonsterBehavior for RoadKnife {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: RoadKnife = RoadKnife;
