use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    if let Some(session) = sim.session_for_character(id)
        && !session.in_arena()
        && session.region != session.home_city
    {
        let conn = session.conn;
        let origin = session.region.clone();
        let city = session.home_city.clone();
        let store = sim.store.clone();
        let result = sim.world.transfer(id, &city, None, |from, to, p| {
            store.travel(
                id,
                &from,
                &to,
                crate::storage::store::Point {
                    x: p.x,
                    y: p.y,
                    height: p.height,
                },
            )
        });
        match result {
            Ok(true) => {
                // Sequence zero identifies a server-initiated homecoming.
                return Ok(crate::events::handlers::session::travel::finish_transfer(
                    sim, conn, id, 0, &origin, &city,
                ));
            }
            Ok(false) => eprintln!("[revive] unavailable home {city} for {id}"),
            Err(error) => eprintln!("[revive] saving home for {id}: {error:#}"),
        }
        // Keep the character playable on the current map on storage failure.
    }
    sim.world.revive(id);
    Ok(vec![Event::Combat(CombatEvent::ActorMoved { actor: id })])
}
