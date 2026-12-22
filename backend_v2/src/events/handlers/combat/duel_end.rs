use anyhow::Result;

use crate::events::{DuelOutcome, Event};
use crate::game::combat::core::cleanup;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, outcome: DuelOutcome) -> Result<Vec<Event>> {
    Ok(end(sim, actor, outcome))
}

/// Java `Battle.endDuel`: end the duel for both sides, clear their combat
/// effects, and restore the duel fields. A defeat also heals both sides and
/// resets their cooldowns, matching the legacy duel victory rule.
pub(super) fn end(sim: &mut Sim, actor: i64, outcome: DuelOutcome) -> Vec<Event> {
    cleanup::end_duel(sim, actor, outcome)
}
