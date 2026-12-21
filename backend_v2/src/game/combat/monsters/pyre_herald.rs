//! Decisions for pyre_herald.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct PyreHerald;

impl MonsterBehavior for PyreHerald {
    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: PyreHerald = PyreHerald;
