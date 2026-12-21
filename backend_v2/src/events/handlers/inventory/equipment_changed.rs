use anyhow::Result;

use crate::events::Event;
use crate::events::handlers::session::common as session_common;
use crate::game::services::battle;
use crate::sim::state::Sim;

/// Recompute stats after a bag change, cancel an in-progress attack, and send
/// the new appearance to the other players in the same region.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(session) = sim
        .sessions
        .values()
        .find(|session| session.character_id == id)
        .cloned()
    else {
        return Ok(Vec::new());
    };
    battle::cancel_battle(sim, &session.region, id);
    if let Some(bag) = sim
        .inventories
        .get(&id)
        .map(|inventory| inventory.bag.clone())
    {
        let items = sim.catalogs.items.clone();
        if let Some(hero) = sim.heroes.get_mut(&id) {
            hero.equip(&bag, &items, sim.tick as i64);
        }
    }
    let viewers: Vec<(crate::ids::ConnId, u16)> = sim
        .sessions
        .values()
        .filter(|peer| {
            peer.character_id != id
                && peer.region == session.region
                && peer.expires == 0
                && !peer.transferring
        })
        .map(|peer| (peer.conn, peer.ack))
        .collect();
    for (conn, sequence) in viewers {
        session_common::appearance(sim, conn, sequence, &session);
    }
    Ok(Vec::new())
}
