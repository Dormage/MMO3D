use anyhow::Result;

use crate::events::Event;
use crate::game::models::position::WorldPosition;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    destination: WorldPosition,
    tick: i64,
) -> Result<Vec<Event>> {
    let events = super::manual_move(sim, id, destination, tick);
    if let Some(session) = sim
        .sessions
        .values_mut()
        .find(|session| session.character_id == id)
    {
        session.rejected = events.is_none();
    }
    Ok(events.unwrap_or_default())
}
