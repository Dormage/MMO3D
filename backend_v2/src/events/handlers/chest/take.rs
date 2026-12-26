use anyhow::Result;

use crate::content::items::{BAG, ItemCatalog};
use crate::events::handlers::inventory::common as inventory;
use crate::events::{ChestEvent, Event, InventoryEvent, InventoryRequest};
use crate::game::models::inventory::{Bag, BagItem, merge, numbered, require, store_item};
use crate::sim::state::Sim;

use super::common;

const FULL: &str = "Make room in your bag.";

pub(super) fn one(
    sim: &mut Sim,
    request: InventoryRequest,
    id: i64,
    uid: i64,
    dest: &str,
) -> Result<Vec<Event>> {
    let result = take(sim, &request, id, |bag, gold, items, catalog| {
        if uid == 0 {
            require(*gold > 0, "Someone took it first.")?;
            bag.gold += i64::from(std::mem::take(gold));
            return Ok("");
        }
        let index = items
            .iter()
            .position(|item| item.uid == uid)
            .ok_or("Someone took it first.")?;
        put(bag, items[index].clone(), dest, catalog)?;
        items.remove(index);
        Ok("")
    });
    finish(sim, request, id, result)
}

/// Take everything that fits. Items without room stay in the chest.
pub(super) fn all(sim: &mut Sim, request: InventoryRequest, id: i64) -> Result<Vec<Event>> {
    let result = take(sim, &request, id, |bag, gold, items, catalog| {
        let before = items.len() + usize::from(*gold > 0);
        bag.gold += i64::from(std::mem::take(gold));
        items.retain(|item| put(bag, item.clone(), "", catalog).is_err());
        require(items.len() < before, FULL)?;
        Ok(if items.is_empty() { "" } else { FULL })
    });
    finish(sim, request, id, result)
}

/// Run `change` on copies, save the bag, and only then empty the chest. A
/// failed save leaves both sides untouched.
fn take(
    sim: &mut Sim,
    request: &InventoryRequest,
    id: i64,
    change: impl FnOnce(
        &mut Bag,
        &mut i32,
        &mut Vec<BagItem>,
        &ItemCatalog,
    ) -> Result<&'static str, String>,
) -> Result<&'static str, String> {
    let chest = sim.chests.get(&id).ok_or("The chest is gone.")?;
    let mut gold = chest.gold;
    let mut items = chest.items.clone();
    require(
        common::in_reach(sim, request.id, id),
        "Move closer to the chest.",
    )?;
    let (mut inventory, mut next) = inventory::copy(sim, request.id)?;
    require(
        request.rev == Some(inventory.revision()),
        "Bag changed. Try again.",
    )?;
    let catalog = sim.catalogs.items.clone();
    let message = change(&mut next, &mut gold, &mut items, &catalog)?;
    inventory::commit(sim, &mut inventory, next, "chest_loot", None)?;
    if let Some(chest) = sim.chests.get_mut(&id) {
        chest.gold = gold;
        chest.items = items;
    }
    Ok(message)
}

/// Store in `dest`, or in the first stack or slot with room when it is empty.
fn put(bag: &mut Bag, mut item: BagItem, dest: &str, catalog: &ItemCatalog) -> Result<(), String> {
    item.uid = bag.serial + 1;
    if dest.is_empty() {
        // `store_item` fills stacks before it notices a full bag.
        let mut slots = bag.slots.clone();
        store_item(&mut slots, item, BAG, catalog)?;
        bag.slots = slots;
    } else {
        require(numbered(dest, BAG), "Choose a bag slot.")?;
        match bag.slots.get_mut(dest) {
            None => {
                bag.slots.insert(dest.to_string(), item);
            }
            Some(stack) => {
                require(
                    merge(&item, Some(stack), catalog)
                        && stack.count + item.count <= catalog.limit(&item.key),
                    "Choose an empty slot or a matching stack.",
                )?;
                stack.count += item.count;
            }
        }
    }
    bag.serial += 1;
    Ok(())
}

fn finish(
    sim: &mut Sim,
    request: InventoryRequest,
    chest: i64,
    result: Result<&'static str, String>,
) -> Result<Vec<Event>> {
    let (message, events) = match result {
        Ok(message) => (
            message.to_string(),
            vec![
                Event::Inventory(InventoryEvent::Changed { id: request.id }),
                Event::Chest(ChestEvent::Changed { chest }),
            ],
        ),
        // Show the true contents again, for example after someone else was faster.
        Err(message) => (message, vec![Event::Chest(ChestEvent::Changed { chest })]),
    };
    if let Some(reply) = request.reply {
        inventory::respond_inventory(sim, request.id, reply, &message);
    }
    Ok(events)
}
