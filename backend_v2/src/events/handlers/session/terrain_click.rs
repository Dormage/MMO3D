use anyhow::Result;

use crate::events::Event;
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::ids::ConnId;
use crate::protocol::{MessageType, Writer};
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
    let stride = 1 + route.len() / 5400;
    let count = route.len().div_ceil(stride);
    let mut data = Writer::with_capacity(1 + count * 12);
    data.write_u8(u8::from(!rejected));
    for index in (0..route.len()).step_by(stride) {
        let point = &route[(index + stride).min(route.len()) - 1];
        data.write_i32(point.x);
        data.write_i32(point.height);
        data.write_i32(point.y);
    }
    common::send(
        sim,
        conn,
        sequence,
        MessageType::EntityMovePlan,
        data.into_bytes(),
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
