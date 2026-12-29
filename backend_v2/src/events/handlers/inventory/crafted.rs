use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::game::services::quest::Cause;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, key: String, tier: i32) -> Result<Vec<Event>> {
    sim.crafted_at.insert(id, sim.now_ms);
    Ok(vec![Event::Quest(QuestEvent::Progress {
        id,
        cause: Cause::Craft,
        target: key,
        tier: Some(tier),
        quantity: 1,
    })])
}
