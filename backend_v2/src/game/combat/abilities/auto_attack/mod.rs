//! Automatic weapon attacks.

pub mod longsword;

use crate::events::event::Event;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::DamageSpec;

/// Build the single damage request shared by basic attack tiers. Per-tier
/// files add their own extra behavior around this call.
pub fn attack(ctx: &AbilityCtx<'_>) -> Vec<Event> {
    let Some(definition) = ctx.definition() else {
        return Vec::new();
    };
    vec![ctx.damage(DamageSpec::attack(
        definition.base_power,
        definition.attack_power_multiplier,
        definition.skill_power_multiplier,
    ))]
}
