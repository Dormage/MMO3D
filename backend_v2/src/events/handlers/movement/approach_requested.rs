use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, target: Point, tick: i64) -> Result<Vec<Event>> {
    Ok(if sim.world.approach_resource(id, target, tick) {
        vec![Event::Movement(MovementEvent::MoveStarted {
            id,
            owner: MovementOwner::CombatChase,
        })]
    } else {
        vec![Event::Movement(MovementEvent::MoveRejected { id })]
    })
}
