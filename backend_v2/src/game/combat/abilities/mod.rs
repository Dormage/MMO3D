//! Ability behavior plugins.
//!
//! One plugin handles one ability tier. The tier file lives next to the other
//! tiers of the same family, and the registry maps the catalog key to it.

use crate::events::event::Event;
use crate::game::combat::core::context::{AbilityCtx, AbilityView};
use crate::game::combat::state::action::HitReport;

pub mod auto_attack;
pub mod guard_cut;

pub trait AbilityBehavior: Sync {
    /// Check the request before the action starts. The core still checks the
    /// target, range, cooldown, and lock.
    fn validate(&self, _view: &AbilityView<'_>) -> Result<(), String> {
        Ok(())
    }

    /// Read-only setup that must pass before item passives and `resolve`.
    fn before_resolve(&self, _ctx: &AbilityCtx<'_>) -> Result<Vec<Event>, String> {
        Ok(Vec::new())
    }

    /// Emit damage, healing, effect, and scheduling events.
    fn resolve(&self, _ctx: &AbilityCtx<'_>) -> Vec<Event> {
        Vec::new()
    }

    /// Run once per target after the final damage request when the target
    /// survives.
    fn after_hit(&self, _ctx: &AbilityCtx<'_>, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }

    /// Run once per target when the final damage request kills the target.
    fn on_kill(&self, _ctx: &AbilityCtx<'_>, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }

    /// Run during cleanup, before the action unlocks.
    fn after_use(&self, _ctx: &AbilityCtx<'_>) -> Vec<Event> {
        Vec::new()
    }
}

static GUARD_CUT_T1: guard_cut::t1::GuardCutT1 = guard_cut::t1::GuardCutT1;
static LONGSWORD_T1: auto_attack::longsword::t1::LongswordT1 =
    auto_attack::longsword::t1::LongswordT1;

static REGISTRY: &[(&str, &dyn AbilityBehavior)] = &[
    ("guard_cut_t1", &GUARD_CUT_T1),
    ("auto_attack_longsword_t1", &LONGSWORD_T1),
];

pub fn get(key: &str) -> Option<&'static dyn AbilityBehavior> {
    REGISTRY
        .iter()
        .find(|(name, _)| *name == key)
        .map(|(_, behavior)| *behavior)
}

pub fn keys() -> impl Iterator<Item = &'static str> {
    REGISTRY.iter().map(|(name, _)| *name)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn registry_maps_active_ability_keys() {
        assert!(get("guard_cut_t1").is_some());
        assert!(get("auto_attack_longsword_t1").is_some());
        assert!(get("guard_cut_t6").is_none());
    }
}
