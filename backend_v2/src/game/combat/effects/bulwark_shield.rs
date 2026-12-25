//! Bulwark shield returns a share of the absorb it used as healing on expiry.

use crate::content::combat::StackPolicy;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct BulwarkShield;

impl EffectBehavior for BulwarkShield {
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

    fn on_expire(&self, ctx: &EffectCtx<'_>, effect: &EffectInstance) -> Vec<Event> {
        let initial = effect.value("bulwark_initial_stacks");
        if initial <= 0 {
            return Vec::new();
        }
        let absorbed = (initial - effect.stacks).max(0);
        let healing = absorbed * 30 / 100;
        if healing <= 0 {
            return Vec::new();
        }
        let target = ctx.target();
        if target.is_none_or(|target| !target.is_hero()) {
            return Vec::new();
        }
        vec![ctx.heal_to(effect.target, healing)]
    }
}

pub static BEHAVIOR: BulwarkShield = BulwarkShield;
