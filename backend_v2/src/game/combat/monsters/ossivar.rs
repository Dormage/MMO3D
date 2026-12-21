//! Decisions for ossivar.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Ossivar;

impl MonsterBehavior for Ossivar {
    fn nova_cast_key(&self) -> Option<&'static str> {
        Some("bone_cathedral")
    }

    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: Ossivar = Ossivar;
