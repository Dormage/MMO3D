//! Decisions for ossivar.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Ossivar;

impl MonsterBehavior for Ossivar {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Ossivar = Ossivar;
