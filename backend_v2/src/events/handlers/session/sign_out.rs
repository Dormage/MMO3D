use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, conn: ConnId) -> Result<Vec<Event>> {
    let mut events = Vec::new();
    if let Some(mut session) = sim.sessions.shift_remove(&conn) {
        crate::game::services::session::retire(sim, &mut session);
        events.push(Event::Combat(CombatEvent::LeaveBattleRequested {
            actor: session.character_id,
        }));
        events.push(Event::Combat(CombatEvent::HeroRemoved {
            actor: session.character_id,
        }));
    }
    sim.disconnect(conn);
    Ok(events)
}
