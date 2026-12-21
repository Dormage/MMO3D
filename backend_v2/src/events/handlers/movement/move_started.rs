use anyhow::Result;

use crate::events::Event;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

pub(super) fn handle(_sim: &mut Sim, _id: i64, _owner: MovementOwner) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
