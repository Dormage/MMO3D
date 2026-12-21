//! Decisions for opal_cobra.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct OpalCobra;

impl MonsterBehavior for OpalCobra {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: OpalCobra = OpalCobra;
