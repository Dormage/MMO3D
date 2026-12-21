use anyhow::Result;

use crate::content::combat::Trigger;
use crate::events::Event;
use crate::game::combat::core::{actions, effects};
use crate::game::combat::state::action::AbilityPhase;

use super::action_common;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    key: String,
) -> Result<Vec<Event>> {
    let Some(state) = actions::current_action(sim, actor) else {
        return Ok(Vec::new());
    };
    if state.id != action_id || state.ability_key != key {
        return Ok(Vec::new());
    }
    let mut events = Vec::new();
    if state.slot != 0 {
        let target = state.target.unwrap_or(actor);
        let hit = effects::TriggerHit::new(
            Trigger::SkillCast,
            actor,
            target,
            state.slot,
            state.id,
            &key,
        );
        let catalog = sim.catalogs.combat.clone();
        events.extend(effects::trigger_effects(&sim.combat, &catalog, &hit));
    }
    if let Some(event) = action_common::ability_event(&state, AbilityPhase::Resolve) {
        events.push(event);
    }
    Ok(events)
}
