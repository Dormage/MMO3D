//! Small instant heal scaled from the caster's skill power.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectApply;

pub struct SmallHeal;

impl EffectBehavior for SmallHeal {
    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let Some(source) = ctx.source() else {
            return Vec::new();
        };
        let healing = 8 + (0.4 * source.skill_power() as f64) as i32;
        if healing <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(incoming.target, healing)]
    }
}

pub static BEHAVIOR: SmallHeal = SmallHeal;
