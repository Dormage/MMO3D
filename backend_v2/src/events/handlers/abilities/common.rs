//! Shared execution path for one generated ability event.

use anyhow::Result;

use crate::events::{AbilityAction, Event};
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, action: AbilityAction, key: &str) -> Result<Vec<Event>> {
    actions::handle_phase(sim, action, key)
}
