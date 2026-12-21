//! Decisions for azure_dragon.

use super::{MonsterBehavior, MonsterCtx, MonsterStep, default_step};

pub struct AzureDragon;

impl MonsterBehavior for AzureDragon {
    fn nova_cast_key(&self) -> Option<&'static str> {
        Some("tempest_break")
    }

    fn think(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_step(ctx)
    }
}

pub static BEHAVIOR: AzureDragon = AzureDragon;
