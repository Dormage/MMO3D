//! Decisions for road_bowyer.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct RoadBowyer;

impl MonsterBehavior for RoadBowyer {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: RoadBowyer = RoadBowyer;
