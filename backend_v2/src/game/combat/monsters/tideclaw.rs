//! Decisions for tideclaw.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Tideclaw;

impl MonsterBehavior for Tideclaw {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Tideclaw = Tideclaw;
