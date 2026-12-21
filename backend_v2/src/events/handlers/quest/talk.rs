use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::game::services::quest::Cause;
use crate::sim::state::Sim;

/// Opening an NPC is the only input needed for talk and deliver objectives.
pub(super) fn handle(sim: &mut Sim, id: i64, npc: i32) -> Result<Vec<Event>> {
    let _ = sim;
    Ok(vec![Event::Quest(QuestEvent::Progress {
        id,
        cause: Cause::Talk,
        target: npc.to_string(),
        tier: None,
        quantity: 1,
    })])
}
