use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryEvent};
use crate::game::models::inventory::Drop;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    key: String,
    amount: i32,
    point: Point,
) -> Result<Vec<Event>> {
    let (mut inventory, mut next) = common::copy(sim, id).map_err(anyhow::Error::msg)?;
    let player = sim
        .world
        .snapshot(id)
        .ok_or_else(|| anyhow::anyhow!("character {id} is not in the world"))?;
    let item = next
        .mint(&key, 1, amount, &sim.catalogs.items)
        .map_err(anyhow::Error::msg)?;
    next.serial += 1;
    next.drops.insert(
        next.serial,
        Drop {
            item: Some(item),
            region: player.region,
            point,
            anchor: point,
            expires: sim.now_ms + 90_000,
            gold: 0,
        },
    );
    let audit = format!("gather_{key}");
    common::commit(sim, &mut inventory, next, &audit, None).map_err(anyhow::Error::msg)?;
    let key = if key == "wood_log" {
        "wood".to_string()
    } else {
        key
    };
    Ok(vec![
        Event::Inventory(InventoryEvent::Changed { id }),
        Event::Inventory(InventoryEvent::Gathered { id, key, amount }),
    ])
}
