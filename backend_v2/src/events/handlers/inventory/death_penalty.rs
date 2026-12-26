use anyhow::Result;
use rand::Rng;

use crate::events::handlers::inventory::common;
use crate::events::session::ClientReply;
use crate::events::{Event, InventoryEvent};
use crate::sim::state::Sim;

/// Chance for each carried or worn item to be destroyed when its owner dies.
const CHANCE: f64 = 0.5;

/// Destroy half of what the fallen hero carries, one roll per slot. The bank,
/// gold, auctions, and quest tools are safe.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let (mut inventory, mut next) = common::copy(sim, id).map_err(anyhow::Error::msg)?;
    let before = inventory.bag.equipment();
    let mut random = rand::rng();
    let carried = next.slots.len();
    next.slots
        .retain(|_, item| item.key == "venom_extractor" || !random.random_bool(CHANCE));
    let lost = carried - next.slots.len();
    if lost == 0 {
        return Ok(Vec::new());
    }
    // Every bag operation expects a main hand, so nobody is left without one.
    if !next.slots.contains_key("main_hand") {
        let sword = next
            .mint("arming_sword", 1, 1, &sim.catalogs.items)
            .map_err(anyhow::Error::msg)?;
        next.slots.insert("main_hand".to_string(), sword);
    }
    common::commit(sim, &mut inventory, next, "death", None).map_err(anyhow::Error::msg)?;
    let mut events = vec![Event::Inventory(InventoryEvent::Changed { id })];
    if inventory.bag.equipment() != before {
        events.push(Event::Inventory(InventoryEvent::EquipmentChanged { id }));
    }
    if let Some(session) = sim.session_for_character(id) {
        let reply = ClientReply {
            conn: session.conn,
            sequence: session.ack,
        };
        let message = format!(
            "Death destroyed {lost} item{}.",
            if lost == 1 { "" } else { "s" }
        );
        common::respond_inventory(sim, id, reply, &message);
    }
    Ok(events)
}
