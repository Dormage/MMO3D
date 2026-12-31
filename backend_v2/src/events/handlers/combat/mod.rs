//! Routes each combat event to one handler file.

use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

mod ability_setup_finished;
mod accessory_used;
mod action_cancelled;
mod action_committed;
mod action_common;
mod action_interrupted;
mod action_resolved;
mod action_started;
mod action_unlocked;
mod actor_moved;
mod attack_target;
mod auto_attack_due;
mod cancel_requested;
mod clear_selection;
mod common;
mod cooldown_reset_requested;
mod damage_applied;
mod damage_requested;
mod defeated;
mod disrupt_consume;
mod duel_end;
mod duel_request;
mod duel_response;
mod effect_apply_requested;
mod effect_expire_due;
mod effect_removed;
mod effect_tick_due;
mod equipment_changed;
mod heal_applied;
mod heal_requested;
mod hero_removed;
mod hero_sync;
mod hero_update_due;
mod inspect_requested;
mod knockback;
mod leave_battle_requested;
mod monster_aggro;
mod monster_decide_due;
mod monster_defense;
mod monster_incoming_target;
mod monster_move_due;
mod monster_population_due;
mod monster_remove;
mod monster_spawn;
mod monster_summon_brood;
mod monster_think_due;
mod monster_turn;
mod monster_update_due;
mod raid;
mod resolve_range_check;
mod shatter_shields;
mod target_entity;
mod target_requested;
mod travel_arrival;
mod use_gear_skill;

#[cfg(test)]
mod balance;
#[cfg(test)]
mod chase_tests;
#[cfg(test)]
mod gear_damage_tests;
#[cfg(test)]
mod pursuit;
#[cfg(test)]
pub(crate) mod tests;

pub fn handle(sim: &mut Sim, event: CombatEvent) -> Result<Vec<Event>> {
    match event {
        CombatEvent::AttackTargetRequested {
            conn,
            sequence,
            target,
        } => attack_target::handle(sim, conn, sequence, target),
        CombatEvent::TargetEntityRequested {
            conn,
            sequence,
            target,
        } => target_entity::handle(sim, conn, sequence, target),
        CombatEvent::InspectRequested {
            conn,
            sequence,
            actor,
            target,
        } => inspect_requested::handle(sim, conn, sequence, actor, target),
        CombatEvent::UseGearSkillRequested {
            conn,
            sequence,
            slot,
            dx,
            dz,
            target,
        } => use_gear_skill::handle(sim, conn, sequence, slot, dx, dz, target),
        CombatEvent::DuelRequested {
            conn,
            sequence,
            target,
        } => duel_request::handle(sim, conn, sequence, target),
        CombatEvent::DuelResponded {
            conn,
            sequence,
            target,
            accept,
        } => duel_response::handle(sim, conn, sequence, target, accept),
        CombatEvent::DuelEndRequested { actor, outcome } => duel_end::handle(sim, actor, outcome),
        CombatEvent::ActionStarted { actor, action_id } => {
            action_started::handle(sim, actor, action_id)
        }
        CombatEvent::ActionCommitted { actor, action_id } => {
            action_committed::handle(sim, actor, action_id)
        }
        CombatEvent::ActionResolved { actor, action_id } => {
            action_resolved::handle(sim, actor, action_id)
        }
        CombatEvent::MonsterActionResolved { actor, action_id } => {
            action_resolved::handle(sim, actor, action_id)
        }
        CombatEvent::ActionCancelled { actor, action_id } => {
            action_cancelled::handle(sim, actor, action_id)
        }
        CombatEvent::CancelRequested { actor } => cancel_requested::handle(sim, actor),
        CombatEvent::AccessoryUsed { actor, item, tier } => {
            accessory_used::handle(sim, actor, item, tier)
        }
        CombatEvent::ResolveRangeCheck {
            actor,
            action_id,
            target,
            range,
            message,
        } => resolve_range_check::handle(sim, actor, action_id, target, range, message),
        CombatEvent::AbilitySetupFinished {
            actor,
            action_id,
            key,
        } => ability_setup_finished::handle(sim, actor, action_id, key),
        CombatEvent::TravelArrival {
            actor,
            action_id,
            key,
            expected_destination,
            target,
            range,
            message,
        } => travel_arrival::handle(
            sim,
            actor,
            action_id,
            key,
            expected_destination,
            target,
            range,
            message,
        ),
        CombatEvent::ActionInterrupted {
            actor,
            action_id,
            reason,
        } => action_interrupted::handle(sim, actor, action_id, reason),
        CombatEvent::ActionUnlocked { actor, action_id } => {
            action_unlocked::handle(sim, actor, action_id)
        }
        CombatEvent::TargetRequested {
            conn,
            sequence,
            actor,
            target,
            action_id,
        } => target_requested::handle(sim, conn, sequence, actor, target, action_id),
        CombatEvent::DamageRequested {
            source,
            target,
            spec,
        } => damage_requested::handle(sim, source, target, spec),
        CombatEvent::MonsterIncomingTarget {
            actor,
            action_id,
            ability_key,
            tier,
            slot,
            target,
            shares,
        } => monster_incoming_target::handle(
            sim,
            actor,
            action_id,
            &ability_key,
            tier,
            slot,
            target,
            shares,
        ),
        CombatEvent::DisruptConsumeRequested { actor } => disrupt_consume::handle(sim, actor),
        CombatEvent::ClearSelectionRequested { actor } => clear_selection::handle(sim, actor),
        CombatEvent::DamageApplied {
            source,
            target,
            amount,
            absorbed,
            hp_before,
            hp_after,
            dot_source,
            ..
        } => damage_applied::handle(
            sim, source, target, amount, absorbed, hp_before, hp_after, dot_source,
        ),
        CombatEvent::HealRequested {
            source,
            target,
            amount,
            origin,
        } => heal_requested::handle(sim, source, target, amount, origin),
        CombatEvent::HealApplied {
            source,
            target,
            amount,
            hp_before,
            hp_after,
            origin,
        } => heal_applied::handle(sim, source, target, amount, hp_before, hp_after, origin),
        CombatEvent::Defeated {
            actor,
            killer,
            from_effect,
        } => defeated::handle(sim, actor, killer, from_effect),
        CombatEvent::EffectApplyRequested { apply } => effect_apply_requested::handle(sim, apply),
        CombatEvent::EffectRemoved {
            target,
            instance,
            reason,
        } => effect_removed::handle(sim, target, instance, reason),
        CombatEvent::ShatterShieldsRequested { target, percent } => {
            shatter_shields::handle(sim, target, percent)
        }
        CombatEvent::EffectTickDue {
            target, instance, ..
        } => effect_tick_due::handle(sim, target, instance),
        CombatEvent::EffectExpireDue {
            target, instance, ..
        } => effect_expire_due::handle(sim, target, instance),
        CombatEvent::AutoAttackDue {
            actor,
            target,
            generation,
        } => auto_attack_due::handle(sim, actor, target, generation),
        CombatEvent::MonsterThinkDue { actor, target } => {
            monster_think_due::handle(sim, actor, target)
        }
        CombatEvent::MonsterDecideDue { actor } => monster_decide_due::handle(sim, actor),
        CombatEvent::MonsterUpdateDue { actor } => monster_update_due::handle(sim, actor),
        CombatEvent::MonsterHeartbeatDue { actor } => monster_turn::heartbeat_due(sim, actor),
        CombatEvent::MonsterRegenDue { actor } => monster_turn::regen_due(sim, actor),
        CombatEvent::MonsterAggro { actor, source } => monster_aggro::handle(sim, actor, source),
        CombatEvent::MonsterRetaliate { actor, source } => {
            monster_aggro::handle(sim, actor, source)
        }
        CombatEvent::MonsterWindupCleared {
            source,
            target,
            key,
            winding,
        } => raid::windup_cleared(sim, source, target, key, winding),
        CombatEvent::KnockbackRequested {
            actor,
            origin,
            tiles,
        } => knockback::handle(sim, actor, origin, tiles),
        CombatEvent::RaidTick {} => raid::tick(sim),
        CombatEvent::RaidRecordAttacker { source, target } => {
            raid::record_attacker(sim, source, target)
        }
        CombatEvent::MonsterSpawn {
            actor,
            species,
            region,
            point,
            aggro,
            leash,
            wander,
            arena_match,
        } => monster_spawn::handle(
            sim,
            actor,
            species,
            region,
            point,
            aggro,
            leash,
            wander,
            arena_match,
        ),
        CombatEvent::MonsterPopulationDue { region } => monster_population_due::handle(sim, region),
        CombatEvent::MonsterSummonBrood {} => monster_summon_brood::handle(sim),
        CombatEvent::MonsterRemove { actor } => monster_remove::handle(sim, actor),
        CombatEvent::MonsterMoveDue { actor } => monster_move_due::handle(sim, actor),
        CombatEvent::EquipmentChanged { actor } => equipment_changed::handle(sim, actor),
        CombatEvent::CooldownResetRequested { actor, except_slot } => {
            cooldown_reset_requested::handle(sim, actor, except_slot)
        }
        CombatEvent::HeroSync { actor } => hero_sync::handle(sim, actor),
        CombatEvent::HeroRemoved { actor } => hero_removed::handle(sim, actor),
        CombatEvent::LeaveBattleRequested { actor } => leave_battle_requested::handle(sim, actor),
        CombatEvent::HeroUpdateDue { actor } => hero_update_due::handle(sim, actor),
        CombatEvent::ActorMoved { actor } => actor_moved::handle(sim, actor),
    }
}

/// Cancel one actor from another domain. Mirrors `Battle.cancel` without
/// routing through an event that would run after the caller's state changes.
pub(crate) fn cancel_actor(sim: &mut Sim, actor: i64) -> Vec<Event> {
    if sim.combat.actor(actor).is_none() {
        Vec::new()
    } else {
        cancel_requested::cancel(sim, actor)
    }
}
