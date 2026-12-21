use anyhow::Result;

use crate::events::Event;
use crate::game::models::position::WorldPosition;
use crate::sim::state::Sim;

pub(super) fn handle(_sim: &mut Sim, _id: i64, _position: WorldPosition) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
