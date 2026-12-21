use anyhow::Result;
use serde_json::Value;

use crate::events::{Event, QuestEvent};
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
    let engaged = sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.aggressive && sim.tick < actor.engaged_until);
    if engaged {
        return Ok(vec![reject(id, "Finish combat before talking.")]);
    }
    match parse(sim, id, kind, payload) {
        Ok(event) => Ok(vec![event]),
        Err(message) => Ok(vec![reject(id, message)]),
    }
}

fn parse(sim: &Sim, id: i64, kind: Kind, payload: &[u8]) -> Result<Event, &'static str> {
    if payload.len() > 4096 {
        return Err("Quest request was too large.");
    }
    let value: Value = serde_json::from_slice(payload)
        .map_err(|_| "Quest request was invalid.")?;
    let body = value.as_object().ok_or("Quest request was invalid.")?;
    let npc = quest_int(body, "npc")?;
    let event = match kind {
        Kind::Open => {
            if !sim.world.near_npc(id, npc) {
                return Err("Move closer to that NPC.");
            }
            QuestEvent::TalkRequested { id, npc }
        }
        Kind::Accept | Kind::Complete => {
            let quest = quest_string(body, "quest")?;
            let revision = quest_int(body, "rev")?;
            if revision != sim.catalogs.quests.revision() {
                return Err("Quest menu changed. Reopen it and try again.");
            }
            if !sim.world.near_npc(id, npc) {
                return Err("Move closer to that NPC.");
            }
            if matches!(kind, Kind::Accept) {
                QuestEvent::AcceptRequested { id, quest: quest.to_string(), npc }
            } else {
                QuestEvent::CompleteRequested { id, quest: quest.to_string(), npc }
            }
        }
    };
    Ok(Event::Quest(event))
}

fn quest_int(
    body: &serde_json::Map<String, Value>,
    name: &str,
) -> Result<i32, &'static str> {
    let value = body.get(name);
    let number = value
        .filter(|value| value.is_number())
        .and_then(Value::as_f64)
        .ok_or(match name {
            "npc" => "Quest request is missing npc.",
            "rev" => "Quest request is missing rev.",
            _ => "Quest request is missing.",
        })?;
    Ok(number as i32)
}

fn quest_string<'a>(
    body: &'a serde_json::Map<String, Value>,
    name: &str,
) -> Result<&'a str, &'static str> {
    body.get(name)
        .and_then(Value::as_str)
        .ok_or(match name {
            "quest" => "Quest request is missing quest.",
            _ => "Quest request is missing.",
        })
}

fn reject(id: i64, reason: &str) -> Event {
    Event::Quest(QuestEvent::Reject {
        id,
        reason: reason.to_string(),
    })
}
