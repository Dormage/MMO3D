use anyhow::Result;

use crate::events::handlers::session::common as session_common;
use crate::events::{CombatEvent, Event};
use crate::game::combat::state::hero as bridge;
use crate::sim::state::Sim;

/// Recompute the legacy hero after a bag change, send the new appearance, and
/// route the combat refresh through the event queue.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let session = sim
        .sessions
        .values()
        .find(|session| session.character_id == id)
        .cloned();
    if let Some(actor) = sim.combat.actor(id).cloned()
        && let Some(hero) = sim.heroes.get_mut(&id)
    {
        bridge::sync_to_hero(
            hero,
            &actor,
            &sim.combat,
            &sim.catalogs.items,
            sim.tick,
        );
    }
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
    if let Some(session) = session {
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
    }
    Ok(vec![
        Event::Combat(CombatEvent::CancelRequested { actor: id }),
        Event::Combat(CombatEvent::EquipmentChanged { actor: id }),
    ])
}
