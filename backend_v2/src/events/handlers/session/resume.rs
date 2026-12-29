use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::sim::state::{ConnectionState, Sim};

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    ticket: Vec<u8>,
) -> Result<Vec<Event>> {
    if sim
        .sessions
        .get(&conn)
        .is_some_and(|session| session.transferring)
    {
        return Ok(Vec::new());
    }
    let eligible = sim
        .connections
        .get(&conn)
        .is_some_and(|info| info.state == ConnectionState::Connected)
        && !sim.sessions.contains_key(&conn);
    if !eligible || ticket.len() != 32 {
        sim.disconnect(conn);
        return Ok(Vec::new());
    }
    let Some(old_key) = sim
        .sessions
        .iter()
        .find(|(_, session)| {
            // A disconnected hero may have died and changed maps while
            // the client was retrying. That client never received the zone.
            (!session.transferring || (!session.connected() && session.ack == 0))
                && session.accepts(&ticket)
        })
        .map(|(key, _)| *key)
    else {
        sim.disconnect(conn);
        return Ok(Vec::new());
    };
    let Some(mut session) = sim.sessions.shift_remove(&old_key) else {
        sim.disconnect(conn);
        return Ok(Vec::new());
    };
    session.conn = conn;
    session.expires = 0;
    if !session.transferring {
        session.ack = sequence;
    }
    session.rejected = false;
    session.initial = true;
    session.quest_stamp.clear();
    session.bag_rev = -1;
    if let Some(info) = sim.connections.get_mut(&conn) {
        info.account_id = session.account_id;
        info.username = session.username.clone();
        info.character_name = session.character_name.clone();
        info.state = ConnectionState::InWorld;
    }
    sim.sessions.insert(conn, session);
    sim.connections.remove(&old_key);
    sim.disconnect(old_key);
    if sim.sessions[&conn].transferring {
        super::common::zone(sim, &sim.sessions[&conn])?;
    } else {
        crate::game::services::arena::sync_conn(sim, conn);
    }
    Ok(Vec::new())
}
