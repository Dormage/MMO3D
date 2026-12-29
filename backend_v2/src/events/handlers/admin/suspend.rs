use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::handlers::session::sign_out;
use crate::ids::ConnId;
use crate::sim::state::Sim;

/// Suspend a character or its account, or lift that. Whoever is suspended
/// leaves the game at once and cannot come back until it is lifted.
pub(super) fn handle(
    sim: &mut Sim,
    character: i64,
    whole_account: bool,
    suspended: bool,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let target = match sim.store.suspend(character, whole_account, suspended) {
        Ok(Ok(target)) => target,
        Ok(Err(message)) => {
            let _ = reply.send(Err(AdminFailure::invalid(message)));
            return Ok(Vec::new());
        }
        Err(error) => {
            eprintln!("[admin] suspending character {character}: {error:#}");
            let _ = reply.send(Err(AdminFailure::internal("dashboard request failed")));
            return Ok(Vec::new());
        }
    };
    let who = if whole_account {
        format!("The account @{}", target.username)
    } else {
        target.name.clone()
    };
    let _ = reply.send(Ok(json!({
        "ok": true,
        "message": if suspended {
            format!("{who} is suspended until you lift it.")
        } else {
            format!("{who} can play again.")
        },
    })));
    if !suspended {
        return Ok(Vec::new());
    }
    let playing: Vec<ConnId> = sim
        .sessions
        .values()
        .filter(|session| {
            if whole_account {
                session.account_id == target.account
            } else {
                session.character_id == character
            }
        })
        .map(|session| session.conn)
        .collect();
    let mut events = Vec::new();
    for conn in playing {
        events.extend(sign_out::handle(sim, conn)?);
    }
    if whole_account {
        // Also someone who is still choosing a character.
        for (conn, info) in &sim.connections {
            if info.account_id == target.account {
                sim.disconnect(*conn);
            }
        }
    }
    Ok(events)
}
