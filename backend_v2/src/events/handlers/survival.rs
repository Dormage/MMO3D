use anyhow::Result;

use crate::events::{Event, SurvivalEvent};
use crate::game::services::survival;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, event: SurvivalEvent) -> Result<Vec<Event>> {
    match event {
        SurvivalEvent::Start { player, detailed } => Ok(survival::start(sim, player, detailed)),
        SurvivalEvent::After { tick } => Ok(survival::after(sim, tick)),
        SurvivalEvent::Damage {
            source,
            target,
            amount,
        } => Ok(survival::record_damage(sim, source, target, amount)),
        SurvivalEvent::Kill { run, actor, killer } => {
            Ok(survival::record_kill(sim, run, actor, killer))
        }
        SurvivalEvent::Spawn { run, slot } => Ok(survival::spawn(sim, run, slot)),
        SurvivalEvent::Finish { run, outcome } => Ok(survival::finish(sim, run, outcome)),
        SurvivalEvent::Acknowledge { run } => Ok(survival::acknowledge(sim, run)),
        SurvivalEvent::SafetyTimeout { run } => Ok(survival::safety_timeout(sim, run)),
    }
}
