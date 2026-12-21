//! Gate and battle-clock helpers shared by combat handlers.

use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) struct Actor {
    pub id: i64,
    pub region: String,
}

/// Match Java's `handle` prologue: no session disconnects, a transferring
/// session ignores the message, and every accepted combat message updates ack.
pub(super) fn begin(sim: &mut Sim, conn: ConnId, sequence: u16) -> Option<Actor> {
    let Some(session) = sim.sessions.get(&conn) else {
        sim.disconnect(conn);
        return None;
    };
    if session.transferring {
        return None;
    }
    let actor = Actor {
        id: session.character_id,
        region: session.region.clone(),
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    Some(actor)
}

pub(super) fn defeated(sim: &Sim, id: i64) -> bool {
    sim.heroes.get(&id).is_none_or(|hero| hero.unit.hp <= 0)
}
