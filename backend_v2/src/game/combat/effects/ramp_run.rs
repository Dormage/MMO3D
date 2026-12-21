//! Ramp Run gains movement speed stacks while it runs.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::StatSheet;
use crate::game::combat::effects::{EffectBehavior, stat_effect};
use crate::game::combat::state::effect::EffectInstance;

pub struct RampRun;

impl EffectBehavior for RampRun {
    fn on_tick(&self, _ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        if effect.stacks < 12 {
            effect.stacks += 1;
        }
        Vec::new()
    }

    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        stat_effect::apply(effect, out);
    }
}

pub static BEHAVIOR: RampRun = RampRun;
