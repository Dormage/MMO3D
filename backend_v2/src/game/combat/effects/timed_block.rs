//! Timed block reduces the next hit and prepares a counter attack.

use crate::events::Event;
use crate::game::combat::core::context::DamageCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::effect::EffectInstance;

pub struct TimedBlock;

impl EffectBehavior for TimedBlock {
    fn modify_damage(
        &self,
        ctx: &DamageCtx<'_>,
        effect: &EffectInstance,
        spec: &mut DamageSpec,
    ) -> Vec<Event> {
        if !ctx.incoming {
            return Vec::new();
        }
        let percent = (38 - effect.tier * 3).max(0);
        spec.amount = spec.amount * percent / 100;
        vec![
            ctx.remove_effect(effect.target, effect.id),
            ctx.apply_effect_self("counter_strike", effect.tier, 1),
        ]
    }
}

pub static BEHAVIOR: TimedBlock = TimedBlock;
