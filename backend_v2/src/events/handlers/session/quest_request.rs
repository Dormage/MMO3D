use anyhow::Result;

use crate::events::{Event, QuestEvent};
use crate::game::services::quest;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

#[derive(Clone, Copy)]
pub(super) enum Kind {
    Open,
    Accept,
    Complete,
}

/// Validate a quest menu request the way Java `questRequest` does. Accepted
/// requests become quest events; every player-visible error is a rejection
/// event so the quest service owns the message and version bump.
pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    kind: Kind,
    payload: &[u8],
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        return Ok(Vec::new());
    }
    let engaged = crate::game::services::combat::active_combat(sim, id);
    if engaged {
        quest::reject(sim, id, Some("Finish combat before talking."));
        return Ok(Vec::new());
    }
    match parse(sim, id, kind, payload) {
        Ok(event) => Ok(vec![event]),
        Err(message) => {
            quest::reject(sim, id, Some(message));
            Ok(Vec::new())
        }
    }
}

fn parse(sim: &Sim, id: i64, kind: Kind, payload: &[u8]) -> Result<Event, &'static str> {
    if payload.len() > 4096 {
        return Err("Quest request was too large.");
    }
    let event = match kind {
        Kind::Open => {
            let npc =
                crate::protocol::requests::open_npc(payload).ok_or("Quest request was invalid.")?;
            if !sim.world.near_npc(id, npc) {
                return Err("Move closer to that NPC.");
            }
            QuestEvent::TalkRequested { id, npc }
        }
        Kind::Accept | Kind::Complete => {
            let request =
                crate::protocol::requests::quest(payload).ok_or("Quest request was invalid.")?;
            if request.rev != sim.catalogs.quests.revision() {
                return Err("Quest menu changed. Reopen it and try again.");
            }
            if !sim.world.near_npc(id, request.npc) {
                return Err("Move closer to that NPC.");
            }
            if matches!(kind, Kind::Accept) {
                QuestEvent::AcceptRequested {
                    id,
                    quest: request.quest,
                    npc: request.npc,
                }
            } else {
                QuestEvent::CompleteRequested {
                    id,
                    quest: request.quest,
                    npc: request.npc,
                }
            }
        }
    };
    Ok(Event::Quest(event))
}
