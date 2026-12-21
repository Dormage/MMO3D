//! Counter Strike adds bonus damage to the next attack and is consumed.

use crate::game::combat::core::context::DamageCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::effect::EffectInstance;

pub struct CounterStrike;

impl EffectBehavior for CounterStrike {
    fn modify_damage(
        &self,
        ctx: &DamageCtx<'_>,
        effect: &EffectInstance,
        spec: &mut DamageSpec,
    ) -> Vec<crate::events::Event> {
        if ctx.incoming || spec.hit != 1 || !spec.tags.iter().any(|tag| tag == "attack") {
            return Vec::new();
        }
        spec.bonus_percent = spec
            .bonus_percent
            .saturating_add(180)
            .saturating_add(20 * effect.tier);
        vec![ctx.remove_effect(effect.target, effect.id)]
    }
}

pub static BEHAVIOR: CounterStrike = CounterStrike;
