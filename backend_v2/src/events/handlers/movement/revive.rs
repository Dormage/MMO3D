use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    sim.world.revive(id);
    Ok(vec![Event::Combat(CombatEvent::ActorMoved { actor: id })])
}
