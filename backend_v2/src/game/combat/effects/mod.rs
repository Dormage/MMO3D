//! Effect behavior plugins.
//!
//! A plugin reads the effect instance and the world, then returns events. The
//! effect handler owns the container and decides whether a proposed change is
//! legal.

use crate::content::combat::{ConsumeTrigger, StackPolicy, Trigger};
use crate::events::event::Event;
use crate::game::combat::core::context::{DamageCtx, EffectCtx};
use crate::game::combat::core::stats::StatSheet;
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::effect::{EffectApply, EffectInstance};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EffectDecision {
    Allow,
    Veto,
}

pub trait EffectBehavior: Sync {
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::FromDefinition
    }

    fn on_apply(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance) -> Vec<Event> {
        Vec::new()
    }

    fn on_tick(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance) -> Vec<Event> {
        Vec::new()
    }

    fn on_expire(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance) -> Vec<Event> {
        Vec::new()
    }

    fn on_consume(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
        _trigger: ConsumeTrigger,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_remove(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance) -> Vec<Event> {
        Vec::new()
    }

    fn blocks_interrupt(&self, _effect: &EffectInstance) -> bool {
        false
    }

    fn modify_stats(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance, _out: &mut StatSheet) {}

    fn modify_effect(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
        _incoming: &mut EffectApply,
    ) -> (EffectDecision, Vec<Event>) {
        (EffectDecision::Allow, Vec::new())
    }

    fn modify_damage(
        &self,
        _ctx: &DamageCtx<'_>,
        _effect: &EffectInstance,
        _spec: &mut DamageSpec,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_trigger(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
        _trigger: Trigger,
    ) -> Vec<Event> {
        Vec::new()
    }
}

pub mod guard_cut;
pub mod sunward_amulet;

static GUARD_CUT: guard_cut::GuardCut = guard_cut::GuardCut;
static SUNWARD_AMULET: sunward_amulet::SunwardAmulet = sunward_amulet::SunwardAmulet;

static REGISTRY: &[(&str, &dyn EffectBehavior)] = &[
    ("guard_cut", &GUARD_CUT),
    ("sunward_amulet_t1", &SUNWARD_AMULET),
    ("sunward_amulet_t2", &SUNWARD_AMULET),
    ("sunward_amulet_t3", &SUNWARD_AMULET),
    ("sunward_amulet_t4", &SUNWARD_AMULET),
    ("sunward_amulet_t5", &SUNWARD_AMULET),
    ("sunward_amulet_t6", &SUNWARD_AMULET),
];

pub fn get(effect_id: &str) -> Option<&'static dyn EffectBehavior> {
    REGISTRY
        .iter()
        .find(|(name, _)| *name == effect_id)
        .map(|(_, behavior)| *behavior)
}

pub fn keys() -> impl Iterator<Item = &'static str> {
    REGISTRY.iter().map(|(name, _)| *name)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn registry_maps_guard_cut_and_amulet_tiers() {
        assert!(get("guard_cut").is_some());
        assert!(get("sunward_amulet_t1").is_some());
        assert!(get("sunward_amulet_t6").is_some());
        assert!(get("stormglass_amulet_t1").is_none());
    }
}
