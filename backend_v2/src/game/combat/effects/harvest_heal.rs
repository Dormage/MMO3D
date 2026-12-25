//! Heal applied after a harvest hit. The YAML value is a flat heal amount.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectApply;

pub struct HarvestHeal;

impl EffectBehavior for HarvestHeal {
    fn duration_ms(&self) -> i32 {
        1
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("heal_percent_of_final_damage", 30)]
    }

    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let healing = incoming.value("heal_percent_of_final_damage");
        if healing <= 0 {
            return Vec::new();
        }
        vec![ctx.heal_to(incoming.target, healing)]
    }
}

pub static BEHAVIOR: HarvestHeal = HarvestHeal;
