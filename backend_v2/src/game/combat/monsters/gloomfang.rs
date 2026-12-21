//! Decisions for gloomfang.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct Gloomfang;

impl MonsterBehavior for Gloomfang {
    fn move_speed(&self) -> i32 {
        4
    }

    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        if ctx.target().is_none()
            && let Some(target) = ctx.pack_target()
        {
            return MonsterStep::Target { target };
        }
        default_step(ctx)
    }
}

pub static BEHAVIOR: Gloomfang = Gloomfang;
