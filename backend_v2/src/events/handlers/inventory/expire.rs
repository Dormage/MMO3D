use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryEvent};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let mut inventory = common::load(sim, id).map_err(anyhow::Error::msg)?;
    let now = sim.now_ms;
    if !inventory.bag.drops.values().any(|drop| drop.expires <= now) {
        return Ok(Vec::new());
    }
    let mut next = inventory.bag.clone();
    next.expire(now);
    common::commit(sim, &mut inventory, next, "expire_drops", None).map_err(anyhow::Error::msg)?;
    Ok(vec![Event::Inventory(InventoryEvent::Changed { id })])
}
