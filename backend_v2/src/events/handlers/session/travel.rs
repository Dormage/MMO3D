use anyhow::Result;

use crate::content::regions;
use crate::events::{CombatEvent, Event};
use crate::ids::ConnId;
use crate::sim::state::Sim;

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
                sim.dirty_locations.remove(&id);
                let saved_location = sim
                    .world
                    .location(id)
                    .map(crate::storage::store::Location::from);
                crate::game::services::battle::leave_battle(sim, &origin, id);
                // Java calls leaveBattle before it updates the session's region
                // and sends the zone packet.
                let mut queued = crate::events::handlers::dispatch_immediate(
                    sim,
                    Event::Combat(CombatEvent::LeaveBattleRequested { actor: id }),
                    |_| false,
                );
                let region = sim
                    .world
                    .snapshot(id)
                    .map(|snapshot| snapshot.region)
                    .unwrap_or_else(|| target.to_string());
                if let Some(session) = sim.sessions.get_mut(&conn) {
                    session.ack = sequence;
                    session.saved = saved_location;
                    session.region = region;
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
                return Ok(queued);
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
