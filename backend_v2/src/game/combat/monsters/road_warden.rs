//! Decisions for road_warden.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct RoadWarden;

impl MonsterBehavior for RoadWarden {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: RoadWarden = RoadWarden;
