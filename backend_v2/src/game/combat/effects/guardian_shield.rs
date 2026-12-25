//! Guardian absorb shield. Abilities can override the base and the defense
//! multiplier in tenths.

use crate::content::combat::StackPolicy;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectApply;

pub struct GuardianShield;

impl EffectBehavior for GuardianShield {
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
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[
            ("shield_base", 50),
            ("shield_defense_multiplier_tenths", 30),
        ]
    }

    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let Some(source) = ctx.actor(incoming.source) else {
            return Vec::new();
        };
        let base = match incoming.value("shield_base") {
            value if value > 0 => value,
            _ => 50,
        };
        let tenths = match incoming.value("shield_defense_multiplier_tenths") {
            value if value > 0 => value,
            _ => 30,
        };
        let amount = base + source.defense() * tenths / 10;
        if amount <= 0 {
            return Vec::new();
        }
        incoming.stacks = amount.min(1_000);
        Vec::new()
    }
}

pub static BEHAVIOR: GuardianShield = GuardianShield;
