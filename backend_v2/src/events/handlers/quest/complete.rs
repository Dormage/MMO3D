use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::game::services::quest::{self, Cause};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, quest_id: &str, npc: i32) -> Result<Vec<Event>> {
    if let Err(reason) = quest::complete(sim, id, quest_id, npc) {
        quest::reject(sim, id, Some(&reason));
        return Ok(Vec::new());
    }
    // A completed quest is an input to quest objectives in other active quests.
    Ok(vec![Event::Quest(QuestEvent::Progress {
        id,
        cause: Cause::Quest,
        target: quest_id.to_string(),
        tier: None,
        quantity: 1,
    })])
}
