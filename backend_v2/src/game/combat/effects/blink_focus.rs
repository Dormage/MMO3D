//! Blink Focus adds damage to the next skill, not the next auto attack.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectApply;

pub struct BlinkFocus;

impl EffectBehavior for BlinkFocus {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("damage_bonus_percent", 20)]
    }

    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let _ = (ctx, incoming);
        Vec::new()
    }
}

pub static BEHAVIOR: BlinkFocus = BlinkFocus;
