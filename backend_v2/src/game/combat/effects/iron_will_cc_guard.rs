//! Iron will guard halves the next incoming stun or root.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::time::duration_ticks;
use crate::game::combat::effects::{EffectBehavior, EffectDecision};
use crate::game::combat::state::effect::{EffectApply, EffectInstance};

pub struct IronWillCcGuard;

impl EffectBehavior for IronWillCcGuard {
    fn modify_effect(
        &self,
        ctx: &EffectCtx<'_>,
        effect: &EffectInstance,
        incoming: &mut EffectApply,
    ) -> (EffectDecision, Vec<Event>) {
        let prison = incoming.tags.iter().any(|tag| tag == "prison");
        let control = incoming
            .tags
            .iter()
            .any(|tag| tag == "stun" || tag == "root");
        if !control || prison {
            return (EffectDecision::Allow, Vec::new());
        }
        let base = if incoming.duration_ticks > 0 {
            incoming.duration_ticks
        } else {
            ctx.definition(&incoming.effect_id)
                .map_or(0, |definition| duration_ticks(definition.duration_ms))
        };
        incoming.duration_ticks = (base / 2).max(1);
        (
            EffectDecision::Allow,
            vec![ctx.remove_effect(effect.target, effect.id)],
        )
    }
}

pub static BEHAVIOR: IronWillCcGuard = IronWillCcGuard;
