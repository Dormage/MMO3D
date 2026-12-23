use anyhow::Result;

use crate::events::Event;
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::ids::ConnId;
use crate::protocol::messages::entity_move_plan::EntityMovePlan;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    point: Point,
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        return Ok(Vec::new());
    }
    let tick = sim.tick as i64;
    let region = navigation_region(sim, id, conn);
    let cell = sim
        .world
        .map(&region)
        .map(|map| map.terrain_click(point))
        .unwrap_or(-1);
    let destination = if cell >= 0 {
        sim.world
            .map(&region)
            .map(|map| map.point(cell).horizontal())
    } else {
        None
    };
    let events = destination
        .and_then(|destination| super::super::movement::manual_move(sim, id, destination, tick));
    let rejected = events.is_none();
    if rejected
        && sim
            .world
            .snapshot(id)
            .is_some_and(|snapshot| snapshot.owner == MovementOwner::Manual)
    {
        sim.world.stop(id, tick);
    }
    let route = if rejected {
        Vec::new()
    } else {
        sim.world.remaining_route(id)
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
        session.rejected = rejected;
    }
    sim.send(
        conn,
        sequence,
        &EntityMovePlan {
            accepted: !rejected,
            route: &route,
        },
    );
    Ok(events.unwrap_or_default())
}

fn navigation_region(sim: &Sim, id: i64, conn: ConnId) -> String {
    sim.combat
        .actor(id)
        .and_then(|actor| actor.region.clone())
        .or_else(|| {
            sim.sessions
                .get(&conn)
                .map(|session| session.region.clone())
        })
        .unwrap_or_default()
}
