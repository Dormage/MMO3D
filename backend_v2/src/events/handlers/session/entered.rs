use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::ids::ConnId;
use crate::sim::state::Sim;

/// Appearance and quest listeners attach here as those systems are ported.
pub(super) fn handle(
    _sim: &mut Sim,
    _conn: ConnId,
    id: i64,
    _region: String,
) -> Result<Vec<Event>> {
    Ok(vec![Event::Combat(CombatEvent::HeroSync { actor: id })])
}
