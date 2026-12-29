use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::ids::ConnId;
use crate::sim::state::Sim;

/// Take the character out of the world at once. Its resume ticket ends with it.
pub(in crate::events::handlers) fn handle(sim: &mut Sim, conn: ConnId) -> Result<Vec<Event>> {
    let mut events = Vec::new();
    if let Some(mut session) = sim.sessions.shift_remove(&conn) {
        crate::game::services::session::retire(sim, &mut session);
        events.extend(crate::events::handlers::dispatch_immediate(
            sim,
            Event::Combat(CombatEvent::LeaveBattleRequested {
                actor: session.character_id,
            }),
            |_| false,
        ));
        events.extend(crate::events::handlers::dispatch_immediate(
            sim,
            Event::Combat(CombatEvent::HeroRemoved {
                actor: session.character_id,
            }),
            |_| false,
        ));
    }
    sim.disconnect(conn);
    Ok(events)
}
