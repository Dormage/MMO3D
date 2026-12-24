//! Nullstone removes one debuff after a weapon skill.

use crate::content::combat::Trigger;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct NullstoneAmulet;

impl EffectBehavior for NullstoneAmulet {
    fn trigger(&self) -> Option<Trigger> {
        Some(Trigger::SkillCast)
    }

    fn on_trigger(
        &self,
        ctx: &EffectCtx<'_>,
        effect: &EffectInstance,
        trigger: Trigger,
    ) -> Vec<Event> {
        if trigger != Trigger::SkillCast {
            return Vec::new();
        }
        if ctx.definition("nullstone_skill_purge").is_none() {
            return Vec::new();
        }
        vec![
            ctx.apply_effect_to(effect.target, "nullstone_skill_purge", effect.tier, 1),
            ctx.accessory(effect),
        ]
    }
}

pub static BEHAVIOR: NullstoneAmulet = NullstoneAmulet;
