use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, destination: Point) -> Result<Vec<Event>> {
    sim.world.relocate(id, destination);
    Ok(vec![Event::Combat(CombatEvent::ActorMoved { actor: id })])
}
