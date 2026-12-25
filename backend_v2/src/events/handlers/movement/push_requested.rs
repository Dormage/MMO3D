use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    source: Point,
    tick: i64,
    tiles: i32,
) -> Result<Vec<Event>> {
    Ok(if sim.world.push(id, source, tick, tiles) {
        vec![Event::Movement(MovementEvent::MoveStarted {
            id,
            owner: MovementOwner::Forced,
        })]
    } else {
        Vec::new()
    })
}
