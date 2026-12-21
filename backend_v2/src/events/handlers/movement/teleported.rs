use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(
    _sim: &mut Sim,
    id: i64,
    _origin: String,
    _destination: String,
) -> Result<Vec<Event>> {
    Ok(vec![Event::Combat(CombatEvent::ActorMoved { actor: id })])
}
