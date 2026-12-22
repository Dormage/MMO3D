use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::services::session as session_service;
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, conn: ConnId) -> Result<Vec<Event>> {
    sim.connections.remove(&conn);
    sim.pending_logins.remove(&conn);
    sim.denied_entry.remove(&conn);
    let Some(session) = sim.sessions.get(&conn) else {
        return Ok(Vec::new());
    };
    if session.ticket.is_some() && !session.transferring {
        // Keep simulating the hero, including damage, while the link recovers.
        let deadline = sim.tick + 1500;
        if let Some(session) = sim.sessions.get_mut(&conn) {
            session.expires = deadline;
        }
    } else if let Some(mut session) = sim.sessions.shift_remove(&conn) {
        session_service::retire(sim, &mut session);
        return Ok(vec![
            Event::Combat(CombatEvent::LeaveBattleRequested {
                actor: session.character_id,
            }),
            Event::Combat(CombatEvent::HeroRemoved {
                actor: session.character_id,
            }),
        ]);
    }
    Ok(Vec::new())
}
