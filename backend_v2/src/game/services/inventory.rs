//! Stateful bag access used by event handlers. Pure inventory rules live in
//! `game::models::inventory`; this module owns loading, expiry, and commits.

use indexmap::IndexMap;

use crate::game::models::inventory::{Bag, Drop, Inventory, require};
use crate::sim::state::Sim;
use crate::storage::market::{OFFER_CHANGED, Sale};
use crate::storage::store::TradeSide;

/// Load a character bag into the simulation cache, creating an empty bag on
/// first access like Java `PlayerStore.inventory`.
pub(crate) fn load(sim: &mut Sim, id: i64) -> Result<Inventory, String> {
    if let Some(inventory) = sim.inventories.get(&id) {
        return Ok(inventory.clone());
    }
    let empty = serde_json::to_string(&Bag::default()).map_err(|error| error.to_string())?;
    let text = sim.store.inventory(id, &empty).map_err(|error| {
        eprintln!("[inventory] loading character {id}: {error:#}");
        "Inventory save failed.".to_string()
    })?;
    let bag: Bag = serde_json::from_str(&text).map_err(|error| {
        eprintln!("[inventory] parsing character {id}: {error}");
        "Inventory save failed.".to_string()
    })?;
    let inventory = Inventory::new(id, bag);
    sim.inventories.insert(id, inventory.clone());
    Ok(inventory)
}

/// Read the newest committed bag and replace the live mirror. Used when a
/// compare-and-swap loses, matching Java `InventoryService.reload`.
pub(crate) fn reload(sim: &mut Sim, id: i64) -> Result<Inventory, String> {
    let empty = serde_json::to_string(&Bag::default()).map_err(|error| error.to_string())?;
    let text = sim.store.inventory(id, &empty).map_err(|error| {
        eprintln!("[inventory] reloading character {id}: {error:#}");
        "Inventory save failed.".to_string()
    })?;
    let bag: Bag = serde_json::from_str(&text).map_err(|error| {
        eprintln!("[inventory] parsing character {id}: {error}");
        "Inventory save failed.".to_string()
    })?;
    let inventory = Inventory::new(id, bag);
    sim.inventories.insert(id, inventory.clone());
    Ok(inventory)
}

/// Copy a bag for a mutation and drop expired ground items first.
pub(crate) fn copy(sim: &mut Sim, id: i64) -> Result<(Inventory, Bag), String> {
    let inventory = load(sim, id)?;
    let mut next = inventory.bag.clone();
    next.expire(sim.now_ms);
    Ok((inventory, next))
}

/// Save a new bag revision. The compare-and-swap matches Java's `rev` guard.
pub(crate) fn commit(
    sim: &mut Sim,
    inventory: &mut Inventory,
    mut next: Bag,
    audit_reason: &str,
    sale: Option<Sale>,
) -> Result<(), String> {
    next.rev += 1;
    let encoded = serde_json::to_string(&next).map_err(|error| error.to_string())?;
    require(
        encoded.encode_utf16().count() <= 60_000,
        "Wait for drops to expire or cancel an order.",
    )?;
    let saved = sim
        .store
        .save_inventory(
            &sim.market,
            inventory.id,
            inventory.bag.rev,
            &encoded,
            audit_reason,
            sale.as_ref(),
        )
        .map_err(|error| {
            if error.to_string() == OFFER_CHANGED {
                return OFFER_CHANGED.to_string();
            }
            eprintln!("[inventory] saving character {}: {error:#}", inventory.id);
            "Inventory save failed.".to_string()
        })?;
    if !saved {
        let fresh = reload(sim, inventory.id)?;
        *inventory = fresh.clone();
        sim.inventories.insert(inventory.id, fresh);
        return Err("Bag changed. Try again.".to_string());
    }
    inventory.bag = next;
    sim.inventories.insert(inventory.id, inventory.clone());
    Ok(())
}

/// Save a death in one step: the victim's stripped bag and, after a player
/// kill, the killer's bag with the loot in `drops`. Either both are saved or
/// neither, so an item can never be lost twice or duplicated.
pub(crate) fn settle_death(
    sim: &mut Sim,
    victim: &mut Inventory,
    mut stripped: Bag,
    looter: Option<(Inventory, Bag)>,
) -> Result<(), String> {
    let side = |inventory: &Inventory, bag: &Bag| -> Result<TradeSide, String> {
        Ok(TradeSide {
            id: inventory.id,
            revision: inventory.bag.rev,
            snapshot: serde_json::to_string(bag).map_err(|error| error.to_string())?,
            instances: Vec::new(),
        })
    };
    stripped.rev += 1;
    let fallen = side(victim, &stripped)?;
    let mut winner = None;
    let mut looter = looter;
    if let Some((inventory, bag)) = &mut looter {
        bag.rev += 1;
        let mut saved = side(inventory, bag)?;
        saved.instances = bag
            .drops
            .iter()
            .filter(|(id, _)| !inventory.bag.drops.contains_key(*id))
            .filter_map(|(_, drop)| drop.item.as_ref()?.instance_id.clone())
            .collect();
        winner = Some(saved);
    }
    sim.store
        .settle_death(&fallen, winner.as_ref())
        .map_err(|error| format!("saving the death of character {}: {error:#}", victim.id))?;
    victim.bag = stripped;
    sim.inventories.insert(victim.id, victim.clone());
    if let Some((mut inventory, bag)) = looter {
        inventory.bag = bag;
        sim.inventories.insert(inventory.id, inventory);
    }
    Ok(())
}

/// Commit expired drops immediately. Java runs this when a session enters the
/// world; the caller decides whether a change notification is needed.
pub(crate) fn expire(sim: &mut Sim, id: i64) -> Result<bool, String> {
    let mut inventory = load(sim, id)?;
    let mut next = inventory.bag.clone();
    next.expire(sim.now_ms);
    if next.drops.len() == inventory.bag.drops.len() {
        return Ok(false);
    }
    commit(sim, &mut inventory, next, "expire_drops", None)?;
    Ok(true)
}

/// Drop keys currently in reach for pickup.
pub(crate) fn nearby(sim: &Sim, id: i64, drops: &IndexMap<i64, Drop>) -> Vec<i64> {
    let mut ids = Vec::new();
    for (key, drop) in drops {
        if drop.expires > sim.now_ms
            && sim
                .world
                .can_collect(id, &drop.region, drop.point, drop.anchor)
        {
            ids.push(*key);
        }
    }
    ids
}

/// A player is at the Black Market only beside service 101 in ruins2.
pub(crate) fn at_market(sim: &Sim, id: i64) -> bool {
    sim.world.near_service(id, 101)
        && sim
            .world
            .snapshot(id)
            .is_some_and(|snapshot| snapshot.region == "ruins2")
}
