//! Sunward Amulet heals a share of skill_power on every skill cast.

use crate::content::combat::Trigger;
use crate::events::event::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::state::effect::EffectInstance;

pub struct SunwardAmulet;

impl crate::game::combat::effects::EffectBehavior for SunwardAmulet {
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
        let Some(source) = ctx.source() else {
            return Vec::new();
        };
        let amount = source.skill_power() * (10 + 5 * effect.tier) / 100;
        let mut events = Vec::new();
        if amount > 0 {
            events.push(ctx.heal_to(effect.target, amount));
        }
        events.push(ctx.accessory(effect));
        events
    }
}

pub static BEHAVIOR: SunwardAmulet = SunwardAmulet;
