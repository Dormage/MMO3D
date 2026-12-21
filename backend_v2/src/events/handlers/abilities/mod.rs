//! Routes each generated ability event to one handler file.

use anyhow::Result;

use crate::events::{AbilityEvent, Event};
use crate::sim::state::Sim;

mod common;

mod aspis_shield_slam_t1;
mod aspis_shield_slam_t2;
mod aspis_shield_slam_t3;
mod aspis_shield_slam_t4;
mod aspis_shield_slam_t5;
mod aspis_shield_slam_t6;
mod auto_attack_flail_t1;
mod auto_attack_flail_t2;
mod auto_attack_flail_t3;
mod auto_attack_flail_t4;
mod auto_attack_flail_t5;
mod auto_attack_flail_t6;
mod auto_attack_great_bow_t1;
mod auto_attack_great_bow_t2;
mod auto_attack_great_bow_t3;
mod auto_attack_great_bow_t4;
mod auto_attack_great_bow_t5;
mod auto_attack_great_bow_t6;
mod auto_attack_long_spear_t1;
mod auto_attack_long_spear_t2;
mod auto_attack_long_spear_t3;
mod auto_attack_long_spear_t4;
mod auto_attack_long_spear_t5;
mod auto_attack_long_spear_t6;
mod auto_attack_longsword_t1;
mod auto_attack_longsword_t2;
mod auto_attack_longsword_t3;
mod auto_attack_longsword_t4;
mod auto_attack_longsword_t5;
mod auto_attack_longsword_t6;
mod auto_attack_recurve_bow_t1;
mod auto_attack_recurve_bow_t2;
mod auto_attack_recurve_bow_t3;
mod auto_attack_recurve_bow_t4;
mod auto_attack_recurve_bow_t5;
mod auto_attack_recurve_bow_t6;
mod auto_attack_s_staff_t1;
mod auto_attack_s_staff_t2;
mod auto_attack_s_staff_t3;
mod auto_attack_s_staff_t4;
mod auto_attack_s_staff_t5;
mod auto_attack_s_staff_t6;
mod auto_attack_scimitar_t1;
mod auto_attack_scimitar_t2;
mod auto_attack_scimitar_t3;
mod auto_attack_scimitar_t4;
mod auto_attack_scimitar_t5;
mod auto_attack_scimitar_t6;
mod auto_attack_trident_t1;
mod auto_attack_trident_t2;
mod auto_attack_trident_t3;
mod auto_attack_trident_t4;
mod auto_attack_trident_t5;
mod auto_attack_trident_t6;
mod auto_attack_waraxe_t1;
mod auto_attack_waraxe_t2;
mod auto_attack_waraxe_t3;
mod auto_attack_waraxe_t4;
mod auto_attack_waraxe_t5;
mod auto_attack_waraxe_t6;
mod bonk_t1;
mod bonk_t2;
mod bonk_t3;
mod bonk_t4;
mod bonk_t5;
mod bonk_t6;
mod chood_focus_t1;
mod chood_focus_t2;
mod chood_focus_t3;
mod chood_focus_t4;
mod chood_focus_t5;
mod chood_focus_t6;
mod coif_cleanse_t1;
mod coif_cleanse_t2;
mod coif_cleanse_t3;
mod coif_cleanse_t4;
mod coif_cleanse_t5;
mod coif_cleanse_t6;
mod curse_t1;
mod curse_t2;
mod curse_t3;
mod curse_t4;
mod curse_t5;
mod curse_t6;
mod dstaff_entangling_roots_t1;
mod dstaff_entangling_roots_t2;
mod dstaff_entangling_roots_t3;
mod dstaff_entangling_roots_t4;
mod dstaff_entangling_roots_t5;
mod dstaff_entangling_roots_t6;
mod execute_t1;
mod execute_t2;
mod execute_t3;
mod execute_t4;
mod execute_t5;
mod execute_t6;
mod firebolt_t1;
mod firebolt_t2;
mod firebolt_t3;
mod firebolt_t4;
mod firebolt_t5;
mod firebolt_t6;
mod flurry_t1;
mod flurry_t2;
mod flurry_t3;
mod flurry_t4;
mod flurry_t5;
mod flurry_t6;
mod gbow_confident_shot_t1;
mod gbow_confident_shot_t2;
mod gbow_confident_shot_t3;
mod gbow_confident_shot_t4;
mod gbow_confident_shot_t5;
mod gbow_confident_shot_t6;
mod gouge_t1;
mod gouge_t2;
mod gouge_t3;
mod gouge_t4;
mod gouge_t5;
mod gouge_t6;
mod guard_cut_t1;
mod guard_cut_t2;
mod guard_cut_t3;
mod guard_cut_t4;
mod guard_cut_t5;
mod guard_cut_t6;
mod harvest_t1;
mod harvest_t2;
mod harvest_t3;
mod harvest_t4;
mod harvest_t5;
mod harvest_t6;
mod impale_t1;
mod impale_t2;
mod impale_t3;
mod impale_t4;
mod impale_t5;
mod impale_t6;
mod kindle_t1;
mod kindle_t2;
mod kindle_t3;
mod kindle_t4;
mod kindle_t5;
mod kindle_t6;
mod kite_guarded_advance_t1;
mod kite_guarded_advance_t2;
mod kite_guarded_advance_t3;
mod kite_guarded_advance_t4;
mod kite_guarded_advance_t5;
mod kite_guarded_advance_t6;
mod lboots_dash_t1;
mod lboots_dash_t2;
mod lboots_dash_t3;
mod lboots_dash_t4;
mod lboots_dash_t5;
mod lboots_dash_t6;
mod leggings_kick_t1;
mod leggings_kick_t2;
mod leggings_kick_t3;
mod leggings_kick_t4;
mod leggings_kick_t5;
mod leggings_kick_t6;
mod lhelmet_hunters_speed_t1;
mod lhelmet_hunters_speed_t2;
mod lhelmet_hunters_speed_t3;
mod lhelmet_hunters_speed_t4;
mod lhelmet_hunters_speed_t5;
mod lhelmet_hunters_speed_t6;
mod life_charge_t1;
mod life_charge_t2;
mod life_charge_t3;
mod life_charge_t4;
mod life_charge_t5;
mod life_charge_t6;
mod life_fracture_t1;
mod life_fracture_t2;
mod life_fracture_t3;
mod life_fracture_t4;
mod life_fracture_t5;
mod life_fracture_t6;
mod lunge_t1;
mod lunge_t2;
mod lunge_t3;
mod lunge_t4;
mod lunge_t5;
mod lunge_t6;
mod mail_hauberk_revenge_t1;
mod mail_hauberk_revenge_t2;
mod mail_hauberk_revenge_t3;
mod mail_hauberk_revenge_t4;
mod mail_hauberk_revenge_t5;
mod mail_hauberk_revenge_t6;
mod mboots_run_away_t1;
mod mboots_run_away_t2;
mod mboots_run_away_t3;
mod mboots_run_away_t4;
mod mboots_run_away_t5;
mod mboots_run_away_t6;
mod melee_auto_attack;
mod nullstone_amulet_t1;
mod nullstone_amulet_t2;
mod nullstone_amulet_t3;
mod nullstone_amulet_t4;
mod nullstone_amulet_t5;
mod nullstone_amulet_t6;
mod pants_haste_t1;
mod pants_haste_t2;
mod pants_haste_t3;
mod pants_haste_t4;
mod pants_haste_t5;
mod pants_haste_t6;
mod pboots_charge_t1;
mod pboots_charge_t2;
mod pboots_charge_t3;
mod pboots_charge_t4;
mod pboots_charge_t5;
mod pboots_charge_t6;
mod phelmet_iron_will_t1;
mod phelmet_iron_will_t2;
mod phelmet_iron_will_t3;
mod phelmet_iron_will_t4;
mod phelmet_iron_will_t5;
mod phelmet_iron_will_t6;
mod plate_chestplate_guardian_t1;
mod plate_chestplate_guardian_t2;
mod plate_chestplate_guardian_t3;
mod plate_chestplate_guardian_t4;
mod plate_chestplate_guardian_t5;
mod plate_chestplate_guardian_t6;
mod pleggings_brace_t1;
mod pleggings_brace_t2;
mod pleggings_brace_t3;
mod pleggings_brace_t4;
mod pleggings_brace_t5;
mod pleggings_brace_t6;
mod poisoned_cut_t1;
mod poisoned_cut_t2;
mod poisoned_cut_t3;
mod poisoned_cut_t4;
mod poisoned_cut_t5;
mod poisoned_cut_t6;
mod rattle_t1;
mod rattle_t2;
mod rattle_t3;
mod rattle_t4;
mod rattle_t5;
mod rattle_t6;
mod rbow_silencing_arrow_t1;
mod rbow_silencing_arrow_t2;
mod rbow_silencing_arrow_t3;
mod rbow_silencing_arrow_t4;
mod rbow_silencing_arrow_t5;
mod rbow_silencing_arrow_t6;
mod reaping_edge_t1;
mod reaping_edge_t2;
mod reaping_edge_t3;
mod reaping_edge_t4;
mod reaping_edge_t5;
mod reaping_edge_t6;
mod rend_t1;
mod rend_t2;
mod rend_t3;
mod rend_t4;
mod rend_t5;
mod rend_t6;
mod robe_time_skip_t1;
mod robe_time_skip_t2;
mod robe_time_skip_t3;
mod robe_time_skip_t4;
mod robe_time_skip_t5;
mod robe_time_skip_t6;
mod round_bash_t1;
mod round_bash_t2;
mod round_bash_t3;
mod round_bash_t4;
mod round_bash_t5;
mod round_bash_t6;
mod shatter_t1;
mod shatter_t2;
mod shatter_t3;
mod shatter_t4;
mod shatter_t5;
mod shatter_t6;
mod shoes_blink_t1;
mod shoes_blink_t2;
mod shoes_blink_t3;
mod shoes_blink_t4;
mod shoes_blink_t5;
mod shoes_blink_t6;
mod stormglass_amulet_t1;
mod stormglass_amulet_t2;
mod stormglass_amulet_t3;
mod stormglass_amulet_t4;
mod stormglass_amulet_t5;
mod stormglass_amulet_t6;
mod sunward_amulet_t1;
mod sunward_amulet_t2;
mod sunward_amulet_t3;
mod sunward_amulet_t4;
mod sunward_amulet_t5;
mod sunward_amulet_t6;
mod tower_wall_t1;
mod tower_wall_t2;
mod tower_wall_t3;
mod tower_wall_t4;
mod tower_wall_t5;
mod tower_wall_t6;
mod tunic_vanish_t1;
mod tunic_vanish_t2;
mod tunic_vanish_t3;
mod tunic_vanish_t4;
mod tunic_vanish_t5;
mod tunic_vanish_t6;
mod veilstitch_amulet_t1;
mod veilstitch_amulet_t2;
mod veilstitch_amulet_t3;
mod veilstitch_amulet_t4;
mod veilstitch_amulet_t5;
mod veilstitch_amulet_t6;
mod verdant_amulet_t1;
mod verdant_amulet_t2;
mod verdant_amulet_t3;
mod verdant_amulet_t4;
mod verdant_amulet_t5;
mod verdant_amulet_t6;
mod waraxe_blood_rush_t1;
mod waraxe_blood_rush_t2;
mod waraxe_blood_rush_t3;
mod waraxe_blood_rush_t4;
mod waraxe_blood_rush_t5;
mod waraxe_blood_rush_t6;

pub fn handle(sim: &mut Sim, event: AbilityEvent) -> Result<Vec<Event>> {
    match event {
        AbilityEvent::AspisShieldSlamT1(action) => aspis_shield_slam_t1::handle(sim, action),
        AbilityEvent::AspisShieldSlamT2(action) => aspis_shield_slam_t2::handle(sim, action),
        AbilityEvent::AspisShieldSlamT3(action) => aspis_shield_slam_t3::handle(sim, action),
        AbilityEvent::AspisShieldSlamT4(action) => aspis_shield_slam_t4::handle(sim, action),
        AbilityEvent::AspisShieldSlamT5(action) => aspis_shield_slam_t5::handle(sim, action),
        AbilityEvent::AspisShieldSlamT6(action) => aspis_shield_slam_t6::handle(sim, action),
        AbilityEvent::AutoAttackFlailT1(action) => auto_attack_flail_t1::handle(sim, action),
        AbilityEvent::AutoAttackFlailT2(action) => auto_attack_flail_t2::handle(sim, action),
        AbilityEvent::AutoAttackFlailT3(action) => auto_attack_flail_t3::handle(sim, action),
        AbilityEvent::AutoAttackFlailT4(action) => auto_attack_flail_t4::handle(sim, action),
        AbilityEvent::AutoAttackFlailT5(action) => auto_attack_flail_t5::handle(sim, action),
        AbilityEvent::AutoAttackFlailT6(action) => auto_attack_flail_t6::handle(sim, action),
        AbilityEvent::AutoAttackGreatBowT1(action) => auto_attack_great_bow_t1::handle(sim, action),
        AbilityEvent::AutoAttackGreatBowT2(action) => auto_attack_great_bow_t2::handle(sim, action),
        AbilityEvent::AutoAttackGreatBowT3(action) => auto_attack_great_bow_t3::handle(sim, action),
        AbilityEvent::AutoAttackGreatBowT4(action) => auto_attack_great_bow_t4::handle(sim, action),
        AbilityEvent::AutoAttackGreatBowT5(action) => auto_attack_great_bow_t5::handle(sim, action),
        AbilityEvent::AutoAttackGreatBowT6(action) => auto_attack_great_bow_t6::handle(sim, action),
        AbilityEvent::AutoAttackLongSpearT1(action) => {
            auto_attack_long_spear_t1::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongSpearT2(action) => {
            auto_attack_long_spear_t2::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongSpearT3(action) => {
            auto_attack_long_spear_t3::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongSpearT4(action) => {
            auto_attack_long_spear_t4::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongSpearT5(action) => {
            auto_attack_long_spear_t5::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongSpearT6(action) => {
            auto_attack_long_spear_t6::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongswordT1(action) => {
            auto_attack_longsword_t1::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongswordT2(action) => {
            auto_attack_longsword_t2::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongswordT3(action) => {
            auto_attack_longsword_t3::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongswordT4(action) => {
            auto_attack_longsword_t4::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongswordT5(action) => {
            auto_attack_longsword_t5::handle(sim, action)
        }
        AbilityEvent::AutoAttackLongswordT6(action) => {
            auto_attack_longsword_t6::handle(sim, action)
        }
        AbilityEvent::AutoAttackRecurveBowT1(action) => {
            auto_attack_recurve_bow_t1::handle(sim, action)
        }
        AbilityEvent::AutoAttackRecurveBowT2(action) => {
            auto_attack_recurve_bow_t2::handle(sim, action)
        }
        AbilityEvent::AutoAttackRecurveBowT3(action) => {
            auto_attack_recurve_bow_t3::handle(sim, action)
        }
        AbilityEvent::AutoAttackRecurveBowT4(action) => {
            auto_attack_recurve_bow_t4::handle(sim, action)
        }
        AbilityEvent::AutoAttackRecurveBowT5(action) => {
            auto_attack_recurve_bow_t5::handle(sim, action)
        }
        AbilityEvent::AutoAttackRecurveBowT6(action) => {
            auto_attack_recurve_bow_t6::handle(sim, action)
        }
        AbilityEvent::AutoAttackSStaffT1(action) => auto_attack_s_staff_t1::handle(sim, action),
        AbilityEvent::AutoAttackSStaffT2(action) => auto_attack_s_staff_t2::handle(sim, action),
        AbilityEvent::AutoAttackSStaffT3(action) => auto_attack_s_staff_t3::handle(sim, action),
        AbilityEvent::AutoAttackSStaffT4(action) => auto_attack_s_staff_t4::handle(sim, action),
        AbilityEvent::AutoAttackSStaffT5(action) => auto_attack_s_staff_t5::handle(sim, action),
        AbilityEvent::AutoAttackSStaffT6(action) => auto_attack_s_staff_t6::handle(sim, action),
        AbilityEvent::AutoAttackScimitarT1(action) => auto_attack_scimitar_t1::handle(sim, action),
        AbilityEvent::AutoAttackScimitarT2(action) => auto_attack_scimitar_t2::handle(sim, action),
        AbilityEvent::AutoAttackScimitarT3(action) => auto_attack_scimitar_t3::handle(sim, action),
        AbilityEvent::AutoAttackScimitarT4(action) => auto_attack_scimitar_t4::handle(sim, action),
        AbilityEvent::AutoAttackScimitarT5(action) => auto_attack_scimitar_t5::handle(sim, action),
        AbilityEvent::AutoAttackScimitarT6(action) => auto_attack_scimitar_t6::handle(sim, action),
        AbilityEvent::AutoAttackTridentT1(action) => auto_attack_trident_t1::handle(sim, action),
        AbilityEvent::AutoAttackTridentT2(action) => auto_attack_trident_t2::handle(sim, action),
        AbilityEvent::AutoAttackTridentT3(action) => auto_attack_trident_t3::handle(sim, action),
        AbilityEvent::AutoAttackTridentT4(action) => auto_attack_trident_t4::handle(sim, action),
        AbilityEvent::AutoAttackTridentT5(action) => auto_attack_trident_t5::handle(sim, action),
        AbilityEvent::AutoAttackTridentT6(action) => auto_attack_trident_t6::handle(sim, action),
        AbilityEvent::AutoAttackWaraxeT1(action) => auto_attack_waraxe_t1::handle(sim, action),
        AbilityEvent::AutoAttackWaraxeT2(action) => auto_attack_waraxe_t2::handle(sim, action),
        AbilityEvent::AutoAttackWaraxeT3(action) => auto_attack_waraxe_t3::handle(sim, action),
        AbilityEvent::AutoAttackWaraxeT4(action) => auto_attack_waraxe_t4::handle(sim, action),
        AbilityEvent::AutoAttackWaraxeT5(action) => auto_attack_waraxe_t5::handle(sim, action),
        AbilityEvent::AutoAttackWaraxeT6(action) => auto_attack_waraxe_t6::handle(sim, action),
        AbilityEvent::BonkT1(action) => bonk_t1::handle(sim, action),
        AbilityEvent::BonkT2(action) => bonk_t2::handle(sim, action),
        AbilityEvent::BonkT3(action) => bonk_t3::handle(sim, action),
        AbilityEvent::BonkT4(action) => bonk_t4::handle(sim, action),
        AbilityEvent::BonkT5(action) => bonk_t5::handle(sim, action),
        AbilityEvent::BonkT6(action) => bonk_t6::handle(sim, action),
        AbilityEvent::ChoodFocusT1(action) => chood_focus_t1::handle(sim, action),
        AbilityEvent::ChoodFocusT2(action) => chood_focus_t2::handle(sim, action),
        AbilityEvent::ChoodFocusT3(action) => chood_focus_t3::handle(sim, action),
        AbilityEvent::ChoodFocusT4(action) => chood_focus_t4::handle(sim, action),
        AbilityEvent::ChoodFocusT5(action) => chood_focus_t5::handle(sim, action),
        AbilityEvent::ChoodFocusT6(action) => chood_focus_t6::handle(sim, action),
        AbilityEvent::CoifCleanseT1(action) => coif_cleanse_t1::handle(sim, action),
        AbilityEvent::CoifCleanseT2(action) => coif_cleanse_t2::handle(sim, action),
        AbilityEvent::CoifCleanseT3(action) => coif_cleanse_t3::handle(sim, action),
        AbilityEvent::CoifCleanseT4(action) => coif_cleanse_t4::handle(sim, action),
        AbilityEvent::CoifCleanseT5(action) => coif_cleanse_t5::handle(sim, action),
        AbilityEvent::CoifCleanseT6(action) => coif_cleanse_t6::handle(sim, action),
        AbilityEvent::CurseT1(action) => curse_t1::handle(sim, action),
        AbilityEvent::CurseT2(action) => curse_t2::handle(sim, action),
        AbilityEvent::CurseT3(action) => curse_t3::handle(sim, action),
        AbilityEvent::CurseT4(action) => curse_t4::handle(sim, action),
        AbilityEvent::CurseT5(action) => curse_t5::handle(sim, action),
        AbilityEvent::CurseT6(action) => curse_t6::handle(sim, action),
        AbilityEvent::DstaffEntanglingRootsT1(action) => {
            dstaff_entangling_roots_t1::handle(sim, action)
        }
        AbilityEvent::DstaffEntanglingRootsT2(action) => {
            dstaff_entangling_roots_t2::handle(sim, action)
        }
        AbilityEvent::DstaffEntanglingRootsT3(action) => {
            dstaff_entangling_roots_t3::handle(sim, action)
        }
        AbilityEvent::DstaffEntanglingRootsT4(action) => {
            dstaff_entangling_roots_t4::handle(sim, action)
        }
        AbilityEvent::DstaffEntanglingRootsT5(action) => {
            dstaff_entangling_roots_t5::handle(sim, action)
        }
        AbilityEvent::DstaffEntanglingRootsT6(action) => {
            dstaff_entangling_roots_t6::handle(sim, action)
        }
        AbilityEvent::ExecuteT1(action) => execute_t1::handle(sim, action),
        AbilityEvent::ExecuteT2(action) => execute_t2::handle(sim, action),
        AbilityEvent::ExecuteT3(action) => execute_t3::handle(sim, action),
        AbilityEvent::ExecuteT4(action) => execute_t4::handle(sim, action),
        AbilityEvent::ExecuteT5(action) => execute_t5::handle(sim, action),
        AbilityEvent::ExecuteT6(action) => execute_t6::handle(sim, action),
        AbilityEvent::FireboltT1(action) => firebolt_t1::handle(sim, action),
        AbilityEvent::FireboltT2(action) => firebolt_t2::handle(sim, action),
        AbilityEvent::FireboltT3(action) => firebolt_t3::handle(sim, action),
        AbilityEvent::FireboltT4(action) => firebolt_t4::handle(sim, action),
        AbilityEvent::FireboltT5(action) => firebolt_t5::handle(sim, action),
        AbilityEvent::FireboltT6(action) => firebolt_t6::handle(sim, action),
        AbilityEvent::FlurryT1(action) => flurry_t1::handle(sim, action),
        AbilityEvent::FlurryT2(action) => flurry_t2::handle(sim, action),
        AbilityEvent::FlurryT3(action) => flurry_t3::handle(sim, action),
        AbilityEvent::FlurryT4(action) => flurry_t4::handle(sim, action),
        AbilityEvent::FlurryT5(action) => flurry_t5::handle(sim, action),
        AbilityEvent::FlurryT6(action) => flurry_t6::handle(sim, action),
        AbilityEvent::GbowConfidentShotT1(action) => gbow_confident_shot_t1::handle(sim, action),
        AbilityEvent::GbowConfidentShotT2(action) => gbow_confident_shot_t2::handle(sim, action),
        AbilityEvent::GbowConfidentShotT3(action) => gbow_confident_shot_t3::handle(sim, action),
        AbilityEvent::GbowConfidentShotT4(action) => gbow_confident_shot_t4::handle(sim, action),
        AbilityEvent::GbowConfidentShotT5(action) => gbow_confident_shot_t5::handle(sim, action),
        AbilityEvent::GbowConfidentShotT6(action) => gbow_confident_shot_t6::handle(sim, action),
        AbilityEvent::GougeT1(action) => gouge_t1::handle(sim, action),
        AbilityEvent::GougeT2(action) => gouge_t2::handle(sim, action),
        AbilityEvent::GougeT3(action) => gouge_t3::handle(sim, action),
        AbilityEvent::GougeT4(action) => gouge_t4::handle(sim, action),
        AbilityEvent::GougeT5(action) => gouge_t5::handle(sim, action),
        AbilityEvent::GougeT6(action) => gouge_t6::handle(sim, action),
        AbilityEvent::GuardCutT1(action) => guard_cut_t1::handle(sim, action),
        AbilityEvent::GuardCutT2(action) => guard_cut_t2::handle(sim, action),
        AbilityEvent::GuardCutT3(action) => guard_cut_t3::handle(sim, action),
        AbilityEvent::GuardCutT4(action) => guard_cut_t4::handle(sim, action),
        AbilityEvent::GuardCutT5(action) => guard_cut_t5::handle(sim, action),
        AbilityEvent::GuardCutT6(action) => guard_cut_t6::handle(sim, action),
        AbilityEvent::HarvestT1(action) => harvest_t1::handle(sim, action),
        AbilityEvent::HarvestT2(action) => harvest_t2::handle(sim, action),
        AbilityEvent::HarvestT3(action) => harvest_t3::handle(sim, action),
        AbilityEvent::HarvestT4(action) => harvest_t4::handle(sim, action),
        AbilityEvent::HarvestT5(action) => harvest_t5::handle(sim, action),
        AbilityEvent::HarvestT6(action) => harvest_t6::handle(sim, action),
        AbilityEvent::ImpaleT1(action) => impale_t1::handle(sim, action),
        AbilityEvent::ImpaleT2(action) => impale_t2::handle(sim, action),
        AbilityEvent::ImpaleT3(action) => impale_t3::handle(sim, action),
        AbilityEvent::ImpaleT4(action) => impale_t4::handle(sim, action),
        AbilityEvent::ImpaleT5(action) => impale_t5::handle(sim, action),
        AbilityEvent::ImpaleT6(action) => impale_t6::handle(sim, action),
        AbilityEvent::KindleT1(action) => kindle_t1::handle(sim, action),
        AbilityEvent::KindleT2(action) => kindle_t2::handle(sim, action),
        AbilityEvent::KindleT3(action) => kindle_t3::handle(sim, action),
        AbilityEvent::KindleT4(action) => kindle_t4::handle(sim, action),
        AbilityEvent::KindleT5(action) => kindle_t5::handle(sim, action),
        AbilityEvent::KindleT6(action) => kindle_t6::handle(sim, action),
        AbilityEvent::KiteGuardedAdvanceT1(action) => kite_guarded_advance_t1::handle(sim, action),
        AbilityEvent::KiteGuardedAdvanceT2(action) => kite_guarded_advance_t2::handle(sim, action),
        AbilityEvent::KiteGuardedAdvanceT3(action) => kite_guarded_advance_t3::handle(sim, action),
        AbilityEvent::KiteGuardedAdvanceT4(action) => kite_guarded_advance_t4::handle(sim, action),
        AbilityEvent::KiteGuardedAdvanceT5(action) => kite_guarded_advance_t5::handle(sim, action),
        AbilityEvent::KiteGuardedAdvanceT6(action) => kite_guarded_advance_t6::handle(sim, action),
        AbilityEvent::LbootsDashT1(action) => lboots_dash_t1::handle(sim, action),
        AbilityEvent::LbootsDashT2(action) => lboots_dash_t2::handle(sim, action),
        AbilityEvent::LbootsDashT3(action) => lboots_dash_t3::handle(sim, action),
        AbilityEvent::LbootsDashT4(action) => lboots_dash_t4::handle(sim, action),
        AbilityEvent::LbootsDashT5(action) => lboots_dash_t5::handle(sim, action),
        AbilityEvent::LbootsDashT6(action) => lboots_dash_t6::handle(sim, action),
        AbilityEvent::LeggingsKickT1(action) => leggings_kick_t1::handle(sim, action),
        AbilityEvent::LeggingsKickT2(action) => leggings_kick_t2::handle(sim, action),
        AbilityEvent::LeggingsKickT3(action) => leggings_kick_t3::handle(sim, action),
        AbilityEvent::LeggingsKickT4(action) => leggings_kick_t4::handle(sim, action),
        AbilityEvent::LeggingsKickT5(action) => leggings_kick_t5::handle(sim, action),
        AbilityEvent::LeggingsKickT6(action) => leggings_kick_t6::handle(sim, action),
        AbilityEvent::LhelmetHuntersSpeedT1(action) => {
            lhelmet_hunters_speed_t1::handle(sim, action)
        }
        AbilityEvent::LhelmetHuntersSpeedT2(action) => {
            lhelmet_hunters_speed_t2::handle(sim, action)
        }
        AbilityEvent::LhelmetHuntersSpeedT3(action) => {
            lhelmet_hunters_speed_t3::handle(sim, action)
        }
        AbilityEvent::LhelmetHuntersSpeedT4(action) => {
            lhelmet_hunters_speed_t4::handle(sim, action)
        }
        AbilityEvent::LhelmetHuntersSpeedT5(action) => {
            lhelmet_hunters_speed_t5::handle(sim, action)
        }
        AbilityEvent::LhelmetHuntersSpeedT6(action) => {
            lhelmet_hunters_speed_t6::handle(sim, action)
        }
        AbilityEvent::LifeChargeT1(action) => life_charge_t1::handle(sim, action),
        AbilityEvent::LifeChargeT2(action) => life_charge_t2::handle(sim, action),
        AbilityEvent::LifeChargeT3(action) => life_charge_t3::handle(sim, action),
        AbilityEvent::LifeChargeT4(action) => life_charge_t4::handle(sim, action),
        AbilityEvent::LifeChargeT5(action) => life_charge_t5::handle(sim, action),
        AbilityEvent::LifeChargeT6(action) => life_charge_t6::handle(sim, action),
        AbilityEvent::LifeFractureT1(action) => life_fracture_t1::handle(sim, action),
        AbilityEvent::LifeFractureT2(action) => life_fracture_t2::handle(sim, action),
        AbilityEvent::LifeFractureT3(action) => life_fracture_t3::handle(sim, action),
        AbilityEvent::LifeFractureT4(action) => life_fracture_t4::handle(sim, action),
        AbilityEvent::LifeFractureT5(action) => life_fracture_t5::handle(sim, action),
        AbilityEvent::LifeFractureT6(action) => life_fracture_t6::handle(sim, action),
        AbilityEvent::LungeT1(action) => lunge_t1::handle(sim, action),
        AbilityEvent::LungeT2(action) => lunge_t2::handle(sim, action),
        AbilityEvent::LungeT3(action) => lunge_t3::handle(sim, action),
        AbilityEvent::LungeT4(action) => lunge_t4::handle(sim, action),
        AbilityEvent::LungeT5(action) => lunge_t5::handle(sim, action),
        AbilityEvent::LungeT6(action) => lunge_t6::handle(sim, action),
        AbilityEvent::MailHauberkRevengeT1(action) => mail_hauberk_revenge_t1::handle(sim, action),
        AbilityEvent::MailHauberkRevengeT2(action) => mail_hauberk_revenge_t2::handle(sim, action),
        AbilityEvent::MailHauberkRevengeT3(action) => mail_hauberk_revenge_t3::handle(sim, action),
        AbilityEvent::MailHauberkRevengeT4(action) => mail_hauberk_revenge_t4::handle(sim, action),
        AbilityEvent::MailHauberkRevengeT5(action) => mail_hauberk_revenge_t5::handle(sim, action),
        AbilityEvent::MailHauberkRevengeT6(action) => mail_hauberk_revenge_t6::handle(sim, action),
        AbilityEvent::MbootsRunAwayT1(action) => mboots_run_away_t1::handle(sim, action),
        AbilityEvent::MbootsRunAwayT2(action) => mboots_run_away_t2::handle(sim, action),
        AbilityEvent::MbootsRunAwayT3(action) => mboots_run_away_t3::handle(sim, action),
        AbilityEvent::MbootsRunAwayT4(action) => mboots_run_away_t4::handle(sim, action),
        AbilityEvent::MbootsRunAwayT5(action) => mboots_run_away_t5::handle(sim, action),
        AbilityEvent::MbootsRunAwayT6(action) => mboots_run_away_t6::handle(sim, action),
        AbilityEvent::MeleeAutoAttack(action) => melee_auto_attack::handle(sim, action),
        AbilityEvent::NullstoneAmuletT1(action) => nullstone_amulet_t1::handle(sim, action),
        AbilityEvent::NullstoneAmuletT2(action) => nullstone_amulet_t2::handle(sim, action),
        AbilityEvent::NullstoneAmuletT3(action) => nullstone_amulet_t3::handle(sim, action),
        AbilityEvent::NullstoneAmuletT4(action) => nullstone_amulet_t4::handle(sim, action),
        AbilityEvent::NullstoneAmuletT5(action) => nullstone_amulet_t5::handle(sim, action),
        AbilityEvent::NullstoneAmuletT6(action) => nullstone_amulet_t6::handle(sim, action),
        AbilityEvent::PantsHasteT1(action) => pants_haste_t1::handle(sim, action),
        AbilityEvent::PantsHasteT2(action) => pants_haste_t2::handle(sim, action),
        AbilityEvent::PantsHasteT3(action) => pants_haste_t3::handle(sim, action),
        AbilityEvent::PantsHasteT4(action) => pants_haste_t4::handle(sim, action),
        AbilityEvent::PantsHasteT5(action) => pants_haste_t5::handle(sim, action),
        AbilityEvent::PantsHasteT6(action) => pants_haste_t6::handle(sim, action),
        AbilityEvent::PbootsChargeT1(action) => pboots_charge_t1::handle(sim, action),
        AbilityEvent::PbootsChargeT2(action) => pboots_charge_t2::handle(sim, action),
        AbilityEvent::PbootsChargeT3(action) => pboots_charge_t3::handle(sim, action),
        AbilityEvent::PbootsChargeT4(action) => pboots_charge_t4::handle(sim, action),
        AbilityEvent::PbootsChargeT5(action) => pboots_charge_t5::handle(sim, action),
        AbilityEvent::PbootsChargeT6(action) => pboots_charge_t6::handle(sim, action),
        AbilityEvent::PhelmetIronWillT1(action) => phelmet_iron_will_t1::handle(sim, action),
        AbilityEvent::PhelmetIronWillT2(action) => phelmet_iron_will_t2::handle(sim, action),
        AbilityEvent::PhelmetIronWillT3(action) => phelmet_iron_will_t3::handle(sim, action),
        AbilityEvent::PhelmetIronWillT4(action) => phelmet_iron_will_t4::handle(sim, action),
        AbilityEvent::PhelmetIronWillT5(action) => phelmet_iron_will_t5::handle(sim, action),
        AbilityEvent::PhelmetIronWillT6(action) => phelmet_iron_will_t6::handle(sim, action),
        AbilityEvent::PlateChestplateGuardianT1(action) => {
            plate_chestplate_guardian_t1::handle(sim, action)
        }
        AbilityEvent::PlateChestplateGuardianT2(action) => {
            plate_chestplate_guardian_t2::handle(sim, action)
        }
        AbilityEvent::PlateChestplateGuardianT3(action) => {
            plate_chestplate_guardian_t3::handle(sim, action)
        }
        AbilityEvent::PlateChestplateGuardianT4(action) => {
            plate_chestplate_guardian_t4::handle(sim, action)
        }
        AbilityEvent::PlateChestplateGuardianT5(action) => {
            plate_chestplate_guardian_t5::handle(sim, action)
        }
        AbilityEvent::PlateChestplateGuardianT6(action) => {
            plate_chestplate_guardian_t6::handle(sim, action)
        }
        AbilityEvent::PleggingsBraceT1(action) => pleggings_brace_t1::handle(sim, action),
        AbilityEvent::PleggingsBraceT2(action) => pleggings_brace_t2::handle(sim, action),
        AbilityEvent::PleggingsBraceT3(action) => pleggings_brace_t3::handle(sim, action),
        AbilityEvent::PleggingsBraceT4(action) => pleggings_brace_t4::handle(sim, action),
        AbilityEvent::PleggingsBraceT5(action) => pleggings_brace_t5::handle(sim, action),
        AbilityEvent::PleggingsBraceT6(action) => pleggings_brace_t6::handle(sim, action),
        AbilityEvent::PoisonedCutT1(action) => poisoned_cut_t1::handle(sim, action),
        AbilityEvent::PoisonedCutT2(action) => poisoned_cut_t2::handle(sim, action),
        AbilityEvent::PoisonedCutT3(action) => poisoned_cut_t3::handle(sim, action),
        AbilityEvent::PoisonedCutT4(action) => poisoned_cut_t4::handle(sim, action),
        AbilityEvent::PoisonedCutT5(action) => poisoned_cut_t5::handle(sim, action),
        AbilityEvent::PoisonedCutT6(action) => poisoned_cut_t6::handle(sim, action),
        AbilityEvent::RattleT1(action) => rattle_t1::handle(sim, action),
        AbilityEvent::RattleT2(action) => rattle_t2::handle(sim, action),
        AbilityEvent::RattleT3(action) => rattle_t3::handle(sim, action),
        AbilityEvent::RattleT4(action) => rattle_t4::handle(sim, action),
        AbilityEvent::RattleT5(action) => rattle_t5::handle(sim, action),
        AbilityEvent::RattleT6(action) => rattle_t6::handle(sim, action),
        AbilityEvent::RbowSilencingArrowT1(action) => rbow_silencing_arrow_t1::handle(sim, action),
        AbilityEvent::RbowSilencingArrowT2(action) => rbow_silencing_arrow_t2::handle(sim, action),
        AbilityEvent::RbowSilencingArrowT3(action) => rbow_silencing_arrow_t3::handle(sim, action),
        AbilityEvent::RbowSilencingArrowT4(action) => rbow_silencing_arrow_t4::handle(sim, action),
        AbilityEvent::RbowSilencingArrowT5(action) => rbow_silencing_arrow_t5::handle(sim, action),
        AbilityEvent::RbowSilencingArrowT6(action) => rbow_silencing_arrow_t6::handle(sim, action),
        AbilityEvent::ReapingEdgeT1(action) => reaping_edge_t1::handle(sim, action),
        AbilityEvent::ReapingEdgeT2(action) => reaping_edge_t2::handle(sim, action),
        AbilityEvent::ReapingEdgeT3(action) => reaping_edge_t3::handle(sim, action),
        AbilityEvent::ReapingEdgeT4(action) => reaping_edge_t4::handle(sim, action),
        AbilityEvent::ReapingEdgeT5(action) => reaping_edge_t5::handle(sim, action),
        AbilityEvent::ReapingEdgeT6(action) => reaping_edge_t6::handle(sim, action),
        AbilityEvent::RendT1(action) => rend_t1::handle(sim, action),
        AbilityEvent::RendT2(action) => rend_t2::handle(sim, action),
        AbilityEvent::RendT3(action) => rend_t3::handle(sim, action),
        AbilityEvent::RendT4(action) => rend_t4::handle(sim, action),
        AbilityEvent::RendT5(action) => rend_t5::handle(sim, action),
        AbilityEvent::RendT6(action) => rend_t6::handle(sim, action),
        AbilityEvent::RobeTimeSkipT1(action) => robe_time_skip_t1::handle(sim, action),
        AbilityEvent::RobeTimeSkipT2(action) => robe_time_skip_t2::handle(sim, action),
        AbilityEvent::RobeTimeSkipT3(action) => robe_time_skip_t3::handle(sim, action),
        AbilityEvent::RobeTimeSkipT4(action) => robe_time_skip_t4::handle(sim, action),
        AbilityEvent::RobeTimeSkipT5(action) => robe_time_skip_t5::handle(sim, action),
        AbilityEvent::RobeTimeSkipT6(action) => robe_time_skip_t6::handle(sim, action),
        AbilityEvent::RoundBashT1(action) => round_bash_t1::handle(sim, action),
        AbilityEvent::RoundBashT2(action) => round_bash_t2::handle(sim, action),
        AbilityEvent::RoundBashT3(action) => round_bash_t3::handle(sim, action),
        AbilityEvent::RoundBashT4(action) => round_bash_t4::handle(sim, action),
        AbilityEvent::RoundBashT5(action) => round_bash_t5::handle(sim, action),
        AbilityEvent::RoundBashT6(action) => round_bash_t6::handle(sim, action),
        AbilityEvent::ShatterT1(action) => shatter_t1::handle(sim, action),
        AbilityEvent::ShatterT2(action) => shatter_t2::handle(sim, action),
        AbilityEvent::ShatterT3(action) => shatter_t3::handle(sim, action),
        AbilityEvent::ShatterT4(action) => shatter_t4::handle(sim, action),
        AbilityEvent::ShatterT5(action) => shatter_t5::handle(sim, action),
        AbilityEvent::ShatterT6(action) => shatter_t6::handle(sim, action),
        AbilityEvent::ShoesBlinkT1(action) => shoes_blink_t1::handle(sim, action),
        AbilityEvent::ShoesBlinkT2(action) => shoes_blink_t2::handle(sim, action),
        AbilityEvent::ShoesBlinkT3(action) => shoes_blink_t3::handle(sim, action),
        AbilityEvent::ShoesBlinkT4(action) => shoes_blink_t4::handle(sim, action),
        AbilityEvent::ShoesBlinkT5(action) => shoes_blink_t5::handle(sim, action),
        AbilityEvent::ShoesBlinkT6(action) => shoes_blink_t6::handle(sim, action),
        AbilityEvent::StormglassAmuletT1(action) => stormglass_amulet_t1::handle(sim, action),
        AbilityEvent::StormglassAmuletT2(action) => stormglass_amulet_t2::handle(sim, action),
        AbilityEvent::StormglassAmuletT3(action) => stormglass_amulet_t3::handle(sim, action),
        AbilityEvent::StormglassAmuletT4(action) => stormglass_amulet_t4::handle(sim, action),
        AbilityEvent::StormglassAmuletT5(action) => stormglass_amulet_t5::handle(sim, action),
        AbilityEvent::StormglassAmuletT6(action) => stormglass_amulet_t6::handle(sim, action),
        AbilityEvent::SunwardAmuletT1(action) => sunward_amulet_t1::handle(sim, action),
        AbilityEvent::SunwardAmuletT2(action) => sunward_amulet_t2::handle(sim, action),
        AbilityEvent::SunwardAmuletT3(action) => sunward_amulet_t3::handle(sim, action),
        AbilityEvent::SunwardAmuletT4(action) => sunward_amulet_t4::handle(sim, action),
        AbilityEvent::SunwardAmuletT5(action) => sunward_amulet_t5::handle(sim, action),
        AbilityEvent::SunwardAmuletT6(action) => sunward_amulet_t6::handle(sim, action),
        AbilityEvent::TowerWallT1(action) => tower_wall_t1::handle(sim, action),
        AbilityEvent::TowerWallT2(action) => tower_wall_t2::handle(sim, action),
        AbilityEvent::TowerWallT3(action) => tower_wall_t3::handle(sim, action),
        AbilityEvent::TowerWallT4(action) => tower_wall_t4::handle(sim, action),
        AbilityEvent::TowerWallT5(action) => tower_wall_t5::handle(sim, action),
        AbilityEvent::TowerWallT6(action) => tower_wall_t6::handle(sim, action),
        AbilityEvent::TunicVanishT1(action) => tunic_vanish_t1::handle(sim, action),
        AbilityEvent::TunicVanishT2(action) => tunic_vanish_t2::handle(sim, action),
        AbilityEvent::TunicVanishT3(action) => tunic_vanish_t3::handle(sim, action),
        AbilityEvent::TunicVanishT4(action) => tunic_vanish_t4::handle(sim, action),
        AbilityEvent::TunicVanishT5(action) => tunic_vanish_t5::handle(sim, action),
        AbilityEvent::TunicVanishT6(action) => tunic_vanish_t6::handle(sim, action),
        AbilityEvent::VeilstitchAmuletT1(action) => veilstitch_amulet_t1::handle(sim, action),
        AbilityEvent::VeilstitchAmuletT2(action) => veilstitch_amulet_t2::handle(sim, action),
        AbilityEvent::VeilstitchAmuletT3(action) => veilstitch_amulet_t3::handle(sim, action),
        AbilityEvent::VeilstitchAmuletT4(action) => veilstitch_amulet_t4::handle(sim, action),
        AbilityEvent::VeilstitchAmuletT5(action) => veilstitch_amulet_t5::handle(sim, action),
        AbilityEvent::VeilstitchAmuletT6(action) => veilstitch_amulet_t6::handle(sim, action),
        AbilityEvent::VerdantAmuletT1(action) => verdant_amulet_t1::handle(sim, action),
        AbilityEvent::VerdantAmuletT2(action) => verdant_amulet_t2::handle(sim, action),
        AbilityEvent::VerdantAmuletT3(action) => verdant_amulet_t3::handle(sim, action),
        AbilityEvent::VerdantAmuletT4(action) => verdant_amulet_t4::handle(sim, action),
        AbilityEvent::VerdantAmuletT5(action) => verdant_amulet_t5::handle(sim, action),
        AbilityEvent::VerdantAmuletT6(action) => verdant_amulet_t6::handle(sim, action),
        AbilityEvent::WaraxeBloodRushT1(action) => waraxe_blood_rush_t1::handle(sim, action),
        AbilityEvent::WaraxeBloodRushT2(action) => waraxe_blood_rush_t2::handle(sim, action),
        AbilityEvent::WaraxeBloodRushT3(action) => waraxe_blood_rush_t3::handle(sim, action),
        AbilityEvent::WaraxeBloodRushT4(action) => waraxe_blood_rush_t4::handle(sim, action),
        AbilityEvent::WaraxeBloodRushT5(action) => waraxe_blood_rush_t5::handle(sim, action),
        AbilityEvent::WaraxeBloodRushT6(action) => waraxe_blood_rush_t6::handle(sim, action),
    }
}
