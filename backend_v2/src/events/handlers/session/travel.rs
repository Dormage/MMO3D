use anyhow::Result;

use crate::content::regions;
use crate::events::{CombatEvent, Event};
use crate::game::services::inventory;
use crate::ids::ConnId;
use crate::sim::state::Sim;
use crate::storage::store::GM;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    request_origin: Option<u8>,
    request_destination: Option<u8>,
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        common::zone_error(sim, conn, sequence, "Defeated");
        return Ok(Vec::new());
    }
    let mut error = "Stand beside the teleporter and choose a valid route.";
    let active = sim.combat.actor(id).map_or_else(
        || {
            sim.heroes
                .get(&id)
                .is_some_and(|hero| hero.combat(sim.tick as i64) == 2)
        },
        |actor| sim.tick < actor.engaged_until && actor.aggressive,
    );
    if active {
        error = "Cannot travel in active combat.";
    } else if let (Some(request_origin), Some(request_destination)) =
        (request_origin, request_destination)
    {
        let origin = regions::name(request_origin);
        let target = regions::name(request_destination);
        // Smuggled goods have to be carried through the dangerous maps.
        if !sim.world.at_road(id, origin, target)
            && sim.store.role(id)? != GM
            && inventory::load(sim, id)
                .map_err(anyhow::Error::msg)?
                .bag
                .carries_contraband(&sim.catalogs.items)
        {
            let error = "The teleporter does not take smuggled goods. Use the roads.";
            common::zone_error(sim, conn, sequence, error);
            return Ok(Vec::new());
        }
        let store = sim.store.clone();
        match sim
            .world
            .teleport(id, origin, target, move |from, to, arrival| {
                store.travel(
                    id,
                    &from,
                    &to,
                    crate::storage::store::Point {
                        x: arrival.x,
                        y: arrival.y,
                        height: arrival.height,
                    },
                )
            }) {
            Ok(true) => {
                return Ok(finish_transfer(sim, conn, id, sequence, origin, target));
            }
            Ok(false) => {}
            Err(failure) => {
                eprintln!("[session] saving travel for character {id}: {failure:#}");
                error = "Could not save your destination. Try again.";
            }
        }
    }
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    common::zone_error(sim, conn, sequence, error);
    Ok(Vec::new())
}

pub(crate) fn finish_transfer(
    sim: &mut Sim,
    conn: ConnId,
    id: i64,
    sequence: u16,
    origin: &str,
    target: &str,
) -> Vec<Event> {
    sim.dirty_locations.remove(&id);
    let saved_location = sim
        .world
        .location(id)
        .map(crate::storage::store::Location::from);
    crate::game::services::battle::leave_battle(sim, origin, id);
    let mut queued = crate::events::handlers::dispatch_immediate(
        sim,
        Event::Combat(CombatEvent::LeaveBattleRequested { actor: id }),
        |_| false,
    );
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
        session.saved = saved_location;
        session.region = target.to_owned();
        session.rejected = false;
        session.initial = true;
        session.transferring = true;
        session.nearby.clear();
    }
    if let Some(session) = sim.sessions.get(&conn)
        && let Err(error) = common::zone(sim, session)
    {
        eprintln!("[session] zone for character {id}: {error:#}");
        sim.disconnect(conn);
    }
    queued.extend(crate::events::handlers::dispatch_immediate(
        sim,
        Event::Combat(CombatEvent::ActorMoved { actor: id }),
        |_| false,
    ));
    queued
}
