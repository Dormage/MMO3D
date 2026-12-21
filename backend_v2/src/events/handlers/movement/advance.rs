use anyhow::Result;

use crate::events::{CombatEvent, Event, MovementEvent};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, tick: i64) -> Result<Vec<Event>> {
    let Some(result) = sim.world.advance(id, tick) else {
        return Ok(Vec::new());
    };
    let mut follow_ups = vec![Event::Combat(CombatEvent::ActorMoved { actor: id })];
    if result.tile_changed {
        follow_ups.push(Event::Movement(MovementEvent::TileChanged {
            id,
            position: result.world_position,
        }));
    }
    if result.arrived {
        follow_ups.push(Event::Movement(MovementEvent::Arrived { id }));
    }
    Ok(follow_ups)
}
