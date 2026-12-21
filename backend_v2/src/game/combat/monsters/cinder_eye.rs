//! Decisions for cinder_eye.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct CinderEye;

impl MonsterBehavior for CinderEye {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: CinderEye = CinderEye;
