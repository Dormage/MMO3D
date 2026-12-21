use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

// Transition facts gain listeners as combat, quests, and session packets are ported.
pub(super) fn handle(_sim: &mut Sim, id: i64, _region: String) -> Result<Vec<Event>> {
    Ok(vec![Event::Combat(CombatEvent::ActorMoved { actor: id })])
}
