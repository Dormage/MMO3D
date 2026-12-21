use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::sim::state::Sim;

/// Bag commits touch collect and deliver objectives.
pub(super) fn handle(_sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    Ok(vec![Event::Quest(QuestEvent::TouchInventory { id })])
}
