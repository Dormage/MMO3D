//! Routes quest events to one handler file per action.

use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::sim::state::Sim;

mod accept;
mod complete;
mod progress;
mod reject;
mod talk;
mod touch_inventory;

pub fn handle(sim: &mut Sim, event: QuestEvent) -> Result<Vec<Event>> {
    match event {
        QuestEvent::Progress {
            id,
            cause,
            target,
            tier,
            quantity,
        } => progress::handle(sim, id, cause, &target, tier, quantity),
        QuestEvent::TalkRequested { id, npc } => talk::handle(sim, id, npc),
        QuestEvent::AcceptRequested { id, quest, npc } => accept::handle(sim, id, &quest, npc),
        QuestEvent::CompleteRequested { id, quest, npc } => {
            complete::handle(sim, id, &quest, npc)
        }
        QuestEvent::Reject { id, reason } => reject::handle(sim, id, &reason),
        QuestEvent::TouchInventory { id } => touch_inventory::handle(sim, id),
    }
}
