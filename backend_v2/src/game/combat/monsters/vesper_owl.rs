//! Decisions for vesper_owl.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct VesperOwl;

impl MonsterBehavior for VesperOwl {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: VesperOwl = VesperOwl;
