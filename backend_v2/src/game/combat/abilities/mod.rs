//! Ability behavior plugins.
//!
//! One plugin handles one ability tier. The tier file lives next to the other
//! tiers of the same family, and the registry maps the catalog key to it.

use crate::events::event::Event;
use crate::game::combat::core::context::{AbilityCtx, AbilityView};
use crate::game::combat::state::action::HitReport;

pub mod attack;
pub mod common;
pub mod melee_auto_attack;
pub mod registry;

// BEGIN GENERATED MODULES
pub mod aspis_shield_slam;
pub mod auto_attack_flail;
pub mod auto_attack_great_bow;
pub mod auto_attack_long_spear;
pub mod auto_attack_longsword;
pub mod auto_attack_recurve_bow;
pub mod auto_attack_s_staff;
pub mod auto_attack_scimitar;
pub mod auto_attack_trident;
pub mod auto_attack_waraxe;
pub mod azure_dragon;
pub mod bilewraith;
pub mod black_dragon;
pub mod black_dragon_brood_fire;
pub mod black_dragon_brood_frost;
pub mod black_dragon_brood_thunder;
pub mod bonk;
pub mod briar_toss;
pub mod burrow_uppercut;
pub mod chood_focus;
pub mod coif_cleanse;
pub mod curse;
pub mod dstaff_entangling_roots;
pub mod earth_stamp;
pub mod eclipse_seraph;
pub mod execute;
pub mod fang_snap;
pub mod firebolt;
pub mod flurry;
pub mod gbow_confident_shot;
pub mod gouge;
pub mod guard_cut;
pub mod harvest;
pub mod impale;
pub mod ivory_sweep;
pub mod kharoz;
pub mod kindle;
pub mod kite_guarded_advance;
pub mod lboots_dash;
pub mod leggings_kick;
pub mod lhelmet_hunters_speed;
pub mod life_charge;
pub mod life_fracture;
pub mod lunge;
pub mod mail_hauberk_revenge;
pub mod mboots_run_away;
pub mod needle_dive;
pub mod ossivar;
pub mod paddle_splash;
pub mod pants_haste;
pub mod pboots_charge;
pub mod phelmet_iron_will;
pub mod plate_chestplate_guardian;
pub mod pleggings_brace;
pub mod poisoned_cut;
pub mod prism_peck;
pub mod orivane;
pub mod prismarch;
pub mod rattle;
pub mod rbow_silencing_arrow;
pub mod reaping_edge;
pub mod rend;
pub mod rimefang;
pub mod robe_time_skip;
pub mod round_bash;
pub mod scramble_pounce;
pub mod shatter;
pub mod shoes_blink;
pub mod snout_rush;
pub mod timber_swipe;
pub mod tower_wall;
pub mod trunk_flick;
pub mod tunic_vanish;
pub mod vesperion;
pub mod veyl;
pub mod vorrakh;
pub mod waraxe_blood_rush;
pub mod woolly_ram;
// END GENERATED MODULES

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

pub fn get(key: &str) -> Option<&'static dyn AbilityBehavior> {
    registry::get(key)
}

pub fn keys() -> impl Iterator<Item = &'static str> {
    registry::keys()
}

/// Effect ids an ability reads before the weapon-skill trigger consumes them.
pub fn preserved_trigger_effects(key: &str) -> &'static [&'static str] {
    if key.starts_with("execute_t") {
        execute::PRESERVED_TRIGGER_EFFECTS
    } else {
        &[]
    }
}

/// Java damage skill events consume the actor's ON_WEAPON_SKILL effects before
/// they queue the damage request. Buff and movement skills do not consume
/// them, so they leave `execution_window` in place.
/// Java `AttackEventFactory` keys can only be basic attacks. Using one in a
/// skill slot makes `SkillEventFactory` fall back to `DefaultSkillEvent`,
/// which consumes the weapon skill trigger and skips the timed block cut.
pub fn is_attack_only(key: &str) -> bool {
    const ATTACK_ONLY_FAMILIES: &[&str] = &[
        "auto_attack_flail_",
        "auto_attack_great_bow_",
        "auto_attack_long_spear_",
        "auto_attack_longsword_",
        "auto_attack_recurve_bow_",
        "auto_attack_scimitar_",
        "auto_attack_s_staff_",
        "auto_attack_trident_",
        "auto_attack_waraxe_",
        "curse_",
        "guard_cut_",
        "kindle_",
        "poisoned_cut_",
        "rattle_",
        "reaping_edge_",
    ];
    ATTACK_ONLY_FAMILIES
        .iter()
        .any(|family| key.starts_with(family))
}

pub fn consumes_weapon_skill_trigger(key: &str) -> bool {
    const DAMAGE_SKILL_FAMILIES: &[&str] = &[
        "aspis_shield_slam_",
        "bonk_",
        "dstaff_entangling_roots_",
        "execute_",
        "firebolt_",
        "flurry_",
        "gbow_confident_shot_",
        "gouge_",
        "harvest_",
        "impale_",
        "life_fracture_",
        "lunge_",
        "rbow_silencing_arrow_",
        "rend_",
        "shatter_",
        "waraxe_blood_rush_",
    ];
    is_attack_only(key)
        || DAMAGE_SKILL_FAMILIES
            .iter()
            .any(|family| key.starts_with(family))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn registry_maps_active_ability_keys() {
        assert!(get("guard_cut_t1").is_some());
        assert!(get("auto_attack_longsword_t1").is_some());
        assert!(get("guard_cut_t6").is_some());
        assert!(get("melee_auto_attack").is_some());
        assert!(get("no_such_ability").is_none());
    }
}
