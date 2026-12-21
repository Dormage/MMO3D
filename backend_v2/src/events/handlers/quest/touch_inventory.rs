use anyhow::Result;

use crate::events::Event;
use crate::game::services::quest;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    quest::touch_inventory(sim, id);
    Ok(Vec::new())
}
