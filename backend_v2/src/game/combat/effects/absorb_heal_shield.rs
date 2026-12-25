//! Absorb shield whose size scales with the caster's defense.

use crate::content::combat::StackPolicy;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectApply;

pub struct AbsorbHealShield;

impl EffectBehavior for AbsorbHealShield {
    fn duration_ms(&self) -> i32 {
        7_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        1_000
    }
    fn is_shield(&self) -> bool {
        true
    }

    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let Some(source) = ctx.actor(incoming.source) else {
            return Vec::new();
        };
        let amount = 35 + 2 * source.defense();
        if amount <= 0 {
            return Vec::new();
        }
        incoming.stacks = amount.min(1_000);
        Vec::new()
    }
}

pub static BEHAVIOR: AbsorbHealShield = AbsorbHealShield;
