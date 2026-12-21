//! Interrupt guard prevents incoming stun and root effects and stops action
//! interruptions while it is active.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::{EffectBehavior, EffectDecision};
use crate::game::combat::state::effect::{EffectApply, EffectInstance};

pub struct InterruptGuard;

impl EffectBehavior for InterruptGuard {
    fn modify_effect(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
        incoming: &mut EffectApply,
    ) -> (EffectDecision, Vec<Event>) {
        let prison = incoming.tags.iter().any(|tag| tag == "prison");
        let control = incoming
            .tags
            .iter()
            .any(|tag| tag == "stun" || tag == "root");
        if control && !prison {
            (EffectDecision::Veto, Vec::new())
        } else {
            (EffectDecision::Allow, Vec::new())
        }
    }

    fn blocks_interrupt(&self, _effect: &EffectInstance) -> bool {
        true
    }
}

pub static BEHAVIOR: InterruptGuard = InterruptGuard;
