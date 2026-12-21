use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::game::models::position::WorldPosition;
use crate::game::services::world::WorldResult;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    destination: WorldPosition,
    tick: i64,
) -> Result<Vec<Event>> {
    Ok(match sim.world.move_to(id, destination, tick) {
        WorldResult::Accepted => vec![Event::Movement(MovementEvent::MoveStarted {
            id,
            owner: MovementOwner::Manual,
        })],
        _ => vec![Event::Movement(MovementEvent::MoveRejected { id })],
    })
}
