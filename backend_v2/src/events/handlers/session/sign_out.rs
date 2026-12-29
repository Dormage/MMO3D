use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::ids::ConnId;
use crate::sim::state::{ConnectionState, Sim};

/// Take the character out of the world at once. Its resume ticket ends with it.
pub(in crate::events::handlers) fn handle(sim: &mut Sim, conn: ConnId) -> Result<Vec<Event>> {
    let events = leave_world(sim, conn);
    sim.disconnect(conn);
    Ok(events)
}

/// Retire the hero just as on sign out, but keep the authenticated connection.
pub(super) fn switch_character(sim: &mut Sim, conn: ConnId, sequence: u16) -> Result<Vec<Event>> {
    let Some(info) = sim.connections.get(&conn) else {
        return Ok(Vec::new());
    };
    let account = info.account_id;
    if info.state != ConnectionState::InWorld
        || !sim
            .sessions
            .get(&conn)
            .is_some_and(|s| s.connected() && s.account_id == account)
    {
        sim.disconnect(conn);
        return Ok(Vec::new());
    }
    let events = leave_world(sim, conn);
    let info = sim.connections.get_mut(&conn).unwrap();
    info.state = ConnectionState::Authenticated;
    info.character_name.clear();
    if let Err(error) = super::common::roster(sim, conn, sequence, account, "") {
        eprintln!("[session] switching character: {error:#}");
        sim.disconnect(conn);
    }
    Ok(events)
}

fn leave_world(sim: &mut Sim, conn: ConnId) -> Vec<Event> {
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
    events
}
