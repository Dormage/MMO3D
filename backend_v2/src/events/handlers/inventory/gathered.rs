use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::game::services::quest::Cause;
use crate::sim::state::Sim;

/// Ground pickups and gathered resources both arrive as gathered goods.
pub(super) fn handle(
    _sim: &mut Sim,
    id: i64,
    key: String,
    amount: i32,
) -> Result<Vec<Event>> {
    Ok(vec![Event::Quest(QuestEvent::Progress {
        id,
        cause: Cause::Gather,
        target: key,
        tier: None,
        quantity: amount,
    })])
}
