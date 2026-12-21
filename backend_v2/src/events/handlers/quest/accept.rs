use anyhow::Result;

use crate::events::Event;
use crate::game::services::quest;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, quest_id: &str, npc: i32) -> Result<Vec<Event>> {
    if let Err(reason) = quest::accept(sim, id, quest_id, npc) {
        quest::reject(sim, id, Some(&reason));
    }
    Ok(Vec::new())
}
