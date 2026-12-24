use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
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
    let mut events = actions::consume_ability_triggers(
        sim,
        actor,
        state.id,
        state.slot,
        state.target,
        &key,
    );
    if let Some(event) = action_common::ability_event(&state, AbilityPhase::Resolve) {
        events.push(event);
    }
    Ok(events)
}
