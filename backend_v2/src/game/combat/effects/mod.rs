//! Effect behavior plugins.
//!
//! A plugin reads the effect instance and the world, then returns events. The
//! effect handler owns the container and decides whether a proposed change is
//! legal.

use crate::content::combat::{ConsumeTrigger, StackPolicy, StackScope, Trigger};
use crate::events::event::Event;
use crate::game::combat::core::context::{DamageCtx, EffectCtx};
use crate::game::combat::core::stats::StatSheet;
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::effect::{EffectApply, EffectInstance};

pub trait EffectBehavior: Sync {
    fn duration_ms(&self) -> i32 { 0 }

    fn tick_interval_ms(&self) -> i32 { 0 }

    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::RefreshDuration
    }

    fn stack_scope(&self) -> StackScope {
        StackScope::PerSource
    }

    fn max_stacks(&self) -> i32 { 0 }

    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::None
    }

    fn is_shield(&self) -> bool { false }

    fn trigger(&self) -> Option<Trigger> { None }

    /// Values the effect constructor installs before ability-specific values
    /// are applied.
    fn default_values(&self) -> &'static [(&'static str, i32)] { &[] }

    fn on_apply(
        &self,
        _ctx: &EffectCtx<'_>,
        _incoming: &mut EffectApply,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_tick(&self, _ctx: &EffectCtx<'_>, _effect: &mut EffectInstance) -> Vec<Event> {
        Vec::new()
    }

    fn on_expire(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance) -> Vec<Event> {
        Vec::new()
    }

    fn is_expired(&self, effect: &EffectInstance, now: u64) -> bool {
        effect.is_expired(now)
    }

    fn blocks_interrupt(&self, _effect: &EffectInstance) -> bool {
        false
    }

    fn blocks_displacement(&self, _effect: &EffectInstance) -> bool {
        false
    }

    fn modify_stats(&self, _ctx: &EffectCtx<'_>, _effect: &EffectInstance, _out: &mut StatSheet) {}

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

/// Stack count for a tier on effects that add tiered stacks. The values match
/// the legacy `STACKS` table.
pub fn tier_stacks(tier: i32) -> i32 {
    match tier {
        1 => 2,
        2 => 3,
        3 => 4,
        4 => 5,
        5 => 6,
        6 => 8,
        _ => 0,
    }
}

pub mod blink_focus;
pub mod bulwark_shield;
pub mod counter_strike;
pub mod displacement_immune;
pub mod dot;
pub mod guard_cut;
pub mod heal_tick;
pub mod interrupt_guard;
pub mod iron_will_cc_guard;
pub mod nullstone_amulet;
pub mod ramp_run;
pub mod registry;
pub mod revenge_stack;
pub mod stat_effect;
pub mod stormglass_amulet;
pub mod sunward_amulet;
pub mod timed_block;
pub mod veilstitch_amulet;
pub mod verdant_amulet;

// BEGIN GENERATED MODULES
pub mod absorb_heal_shield;
pub mod aimed_slow;
pub mod ashen_charge;
pub mod aspis_stun;
pub mod blood_contract;
pub mod blood_rush;
pub mod bone_prison;
pub mod bonk_stun;
pub mod boot_charge;
pub mod bow_slow_stack;
pub mod braced_shot;
pub mod brookglass_step;
pub mod chilled;
pub mod confident_shot;
pub mod cooldown_focus;
pub mod crystal_crack;
pub mod crystal_shatter;
pub mod crystal_shatter_empowered;
pub mod damage_weakened;
pub mod deep_wound;
pub mod deepdelver;
pub mod defiance_guard;
pub mod disrupt;
pub mod double_damage;
pub mod execution_window;
pub mod exposed;
pub mod extended_reach;
pub mod firebrand;
pub mod flow;
pub mod focus_attack_power;
pub mod focus_skill_power;
pub mod gilded_moth;
pub mod guarded_shield;
pub mod guardian_shield;
pub mod harvest_heal;
pub mod harvest_heal_empowered;
pub mod haste;
pub mod heel_crush;
pub mod hollow_moon;
pub mod hunters_sight;
pub mod hunters_speed;
pub mod ice_root;
pub mod impale_slow;
pub mod iron_will;
pub mod ironroot_bind;
pub mod kite_guard;
pub mod knotbound;
pub mod leg_brace;
pub mod life_decay;
pub mod lifesteal;
pub mod lunge_recovery;
pub mod lunge_slow;
pub mod measured_swing;
pub mod mossbound_ring;
pub mod moving_shot;
pub mod nature_root;
pub mod nullstone_skill_purge;
pub mod patch_up_shield;
pub mod piercing_shot;
pub mod piercing_slow;
pub mod rapid;
pub mod rattled;
pub mod reaper_lifesteal;
pub mod reaping_edge;
pub mod recurve_rhythm;
pub mod regen_run;
pub mod rend_bonus;
pub mod roll_guard;
pub mod roll_immunity;
pub mod roll_strike;
pub mod run_away;
pub mod second_wind;
pub mod shattered_defense;
pub mod shield_bash_stun;
pub mod silenced;
pub mod small_heal;
pub mod small_shield;
pub mod spear_range;
pub mod spear_slow;
pub mod spring_strike;
pub mod starling_ring;
pub mod starling_wind;
pub mod steady_shot;
pub mod stealth;
pub mod sun_seal;
pub mod thorn_reflect;
pub mod torn_guard;
pub mod tower_bubble;
pub mod tower_wall;
pub mod trained_shot;
pub mod trident_slow;
pub mod vanish;
pub mod veilstitch_skill_speed_t1;
pub mod veilstitch_skill_speed_t2;
pub mod veilstitch_skill_speed_t3;
pub mod veilstitch_skill_speed_t4;
pub mod veilstitch_skill_speed_t5;
pub mod veilstitch_skill_speed_t6;
pub mod verdant_skill_speed_t1;
pub mod verdant_skill_speed_t2;
pub mod verdant_skill_speed_t3;
pub mod verdant_skill_speed_t4;
pub mod verdant_skill_speed_t5;
pub mod verdant_skill_speed_t6;
pub mod verdant_speed;
pub mod wall_slow;
pub mod yield_boost;
// END GENERATED MODULES

pub fn get(effect_id: &str) -> Option<&'static dyn EffectBehavior> {
    registry::get(effect_id)
}

pub fn keys() -> impl Iterator<Item = &'static str> {
    registry::keys()
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn registry_maps_guard_cut_and_amulet_tiers() {
        assert!(get("guard_cut").is_some());
        assert!(get("sunward_amulet_t1").is_some());
        assert!(get("sunward_amulet_t6").is_some());
        assert!(get("stormglass_amulet_t1").is_some());
    }
}
