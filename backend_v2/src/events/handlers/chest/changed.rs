use anyhow::Result;

use crate::events::{ChestEvent, Event};
use crate::protocol::messages::chest_update::ChestUpdate;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(chest) = sim.chests.get(&id) else {
        return Ok(Vec::new());
    };
    if chest.is_empty() {
        return Ok(vec![Event::Chest(ChestEvent::Despawn { chest: id })]);
    }
    for hero in &chest.viewers {
        common::send(sim, *hero, &ChestUpdate::Contents { id, chest });
    }
    Ok(Vec::new())
}
