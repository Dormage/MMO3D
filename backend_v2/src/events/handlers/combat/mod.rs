//! Routes each combat event to one handler file.

use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

mod ability_unavailable;
mod attack_target;
mod common;
mod duel_request;
mod duel_response;
mod target_entity;
mod use_gear_skill;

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
        CombatEvent::AbilityUnavailable { conn, slot, target } => {
            ability_unavailable::handle(sim, conn, slot, target)
        }
    }
}
