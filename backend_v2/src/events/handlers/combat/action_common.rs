//! Helpers shared by the action lifecycle handlers.

use crate::events::{AbilityAction, AbilityEvent, Event};
use crate::game::combat::state::action::{AbilityPhase, ActionState};

pub(super) fn ability_event(state: &ActionState, phase: AbilityPhase) -> Option<Event> {
    let action = AbilityAction {
        action_id: state.id,
        conn: None,
        sequence: 0,
        actor: state.actor,
        region: String::new(),
        slot: state.slot,
        target: state.target.map(|target| target as i32),
        source: state.source,
        phase: Some(phase),
    };
    AbilityEvent::for_key(&state.ability_key, action).map(Event::Ability)
}
