//! Revenge stacks build when a hero survives a hit.

use crate::content::combat::Trigger;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::StatSheet;
use crate::game::combat::effects::{EffectBehavior, stat_effect, tier_stacks};
use crate::game::combat::state::effect::EffectInstance;

pub struct RevengeStack;

impl EffectBehavior for RevengeStack {
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        stat_effect::apply(effect, out);
    }

    fn on_trigger(
        &self,
        ctx: &EffectCtx<'_>,
        effect: &EffectInstance,
        trigger: Trigger,
    ) -> Vec<Event> {
        if trigger != Trigger::HitTaken {
            return Vec::new();
        }
        let hp_before = ctx.source().map_or(0, |source| source.hp);
        if ctx.loss <= 0 || ctx.loss >= hp_before {
            return Vec::new();
        }
        let stacks = tier_stacks(effect.tier);
        if stacks <= 0 {
            return Vec::new();
        }
        vec![ctx.apply_effect_to(effect.target, "revenge_stack", effect.tier, stacks)]
    }
}

pub static BEHAVIOR: RevengeStack = RevengeStack;
