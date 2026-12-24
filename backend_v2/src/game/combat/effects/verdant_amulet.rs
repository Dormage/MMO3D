//! Verdant grants movement speed stacks after weapon skills.

use crate::content::combat::Trigger;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct VerdantAmulet;

impl EffectBehavior for VerdantAmulet {
    fn trigger(&self) -> Option<Trigger> {
        Some(Trigger::SkillCast)
    }

    fn on_trigger(
        &self,
        ctx: &EffectCtx<'_>,
        effect: &EffectInstance,
        trigger: Trigger,
    ) -> Vec<Event> {
        if trigger != Trigger::SkillCast || ctx.slot != 1 {
            return Vec::new();
        }
        let key = format!("verdant_skill_speed_t{}", effect.tier);
        if ctx.definition(&key).is_none() {
            return Vec::new();
        }
        vec![
            ctx.apply_effect_to(ctx.source, &key, effect.tier, effect.tier + 2),
            ctx.accessory(effect),
        ]
    }
}

pub static BEHAVIOR: VerdantAmulet = VerdantAmulet;
