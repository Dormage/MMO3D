//! Bulwark shield heals part of the damage it absorbed when it leaves.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct BulwarkShield;

impl EffectBehavior for BulwarkShield {
    fn on_expire(&self, ctx: &EffectCtx<'_>, effect: &EffectInstance) -> Vec<Event> {
        heal(ctx, effect)
    }

    fn on_remove(&self, ctx: &EffectCtx<'_>, effect: &EffectInstance) -> Vec<Event> {
        heal(ctx, effect)
    }
}

fn heal(ctx: &EffectCtx<'_>, effect: &EffectInstance) -> Vec<Event> {
    let amount = effect.absorbed * 30 / 100;
    if amount <= 0 {
        return Vec::new();
    }
    vec![ctx.heal_to(effect.target, amount)]
}

pub static BEHAVIOR: BulwarkShield = BulwarkShield;
