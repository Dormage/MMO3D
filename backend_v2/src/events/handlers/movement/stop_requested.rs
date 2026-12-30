use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::services::world::WorldResult;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, tick: i64) -> Result<Vec<Event>> {
    if let Some(actor) = sim.combat.actor_mut(id) {
        actor.resume = None;
    }
    Ok(vec![if sim.world.stop(id, tick) == WorldResult::Stopped {
        Event::Movement(MovementEvent::MoveStopped { id })
    } else {
        Event::Movement(MovementEvent::StopRejected { id })
    }])
}
