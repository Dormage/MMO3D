//! Blink Focus adds bonus damage to the next non-basic attack and is consumed.

use crate::events::Event;
use crate::game::combat::core::context::DamageCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::effect::EffectInstance;

pub struct BlinkFocus;

impl EffectBehavior for BlinkFocus {
    fn modify_damage(
        &self,
        ctx: &DamageCtx<'_>,
        effect: &EffectInstance,
        spec: &mut DamageSpec,
    ) -> Vec<Event> {
        if ctx.incoming
            || spec.hit != 1
            || !spec.tags.iter().any(|tag| tag == "attack")
            || spec.tags.iter().any(|tag| tag == "basic")
        {
            return Vec::new();
        }
        spec.bonus_percent = spec.bonus_percent.saturating_add(20);
        vec![ctx.remove_effect(effect.target, effect.id)]
    }
}

pub static BEHAVIOR: BlinkFocus = BlinkFocus;
