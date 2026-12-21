//! Healing over time effects and one-shot heal effects.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct HealTick;

impl EffectBehavior for HealTick {
    fn on_apply(&self, ctx: &EffectCtx<'_>, effect: &EffectInstance) -> Vec<Event> {
        if effect.effect_id == "mossbound_heal" {
            let amount = ctx.target().map_or(0, |target| target.max_hp() * 10 / 100);
            if amount > 0 {
                return vec![ctx.heal_to(effect.target, amount)];
            }
        }
        Vec::new()
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let amount = match effect.effect_id.as_str() {
            "touch_of_nature" => 5 * effect.stacks,
            "druid_regen" => 6,
            "regen_run" | "rejuvenation" => 4 * effect.stacks,
            _ => 0,
        };
        if amount <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(effect.target, amount)]
    }
}

pub static BEHAVIOR: HealTick = HealTick;
