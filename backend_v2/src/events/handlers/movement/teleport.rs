use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    origin: String,
    destination: String,
) -> Result<Vec<Event>> {
    let store = sim.store.clone();
    let accepted = sim
        .world
        .teleport(id, &origin, &destination, move |from, to, arrival| {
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
        })?;
    Ok(vec![if accepted {
        Event::Movement(MovementEvent::Teleported {
            id,
            origin,
            destination,
        })
    } else {
        Event::Movement(MovementEvent::TeleportRejected { id })
    }])
}
