use anyhow::Result;
use rand::Rng;
use rand::seq::SliceRandom;

use crate::content::items::ItemCatalog;
use crate::events::handlers::inventory::common;
use crate::events::session::ClientReply;
use crate::events::{Event, InventoryEvent};
use crate::game::models::inventory::{Bag, BagItem, Drop};
use crate::game::models::nav::Point;
use crate::game::services::inventory::settle_death;
use crate::sim::state::Sim;
use crate::storage::store::GM;

/// Milliseconds the killer has to collect the loot.
const LIFETIME_MS: i64 = 60_000;

/// Saved bags may have 60,000 characters. Loot stops well before that.
const ROOM: usize = 55_000;

/// The fallen hero loses everything worn, carried, or lying on the ground in
/// their name. A player who made the kill may loot a random half; the rest is
/// destroyed. Gold, the bank, auctions, and items that cannot be destroyed are
/// safe, and game masters lose nothing.
pub(super) fn handle(sim: &mut Sim, id: i64, killer: Option<i64>) -> Result<Vec<Event>> {
    if sim.store.role(id)? == GM {
        return Ok(Vec::new());
    }
    let (mut victim, mut next) = common::copy(sim, id).map_err(anyhow::Error::msg)?;
    let mut lost = strip(&mut next, &sim.catalogs.items);
    if lost.is_empty() {
        return Ok(Vec::new());
    }
    // Every bag operation expects a main hand, so nobody is left without one.
    if !next.slots.contains_key("main_hand") {
        let sword = next
            .mint("arming_sword", 1, 1, &sim.catalogs.items)
            .map_err(anyhow::Error::msg)?;
        next.slots.insert("main_hand".to_string(), sword);
    }

    let total = lost.len();
    let killer = killer.filter(|killer| {
        *killer != id
            && sim
                .combat
                .actor(*killer)
                .is_some_and(|actor| actor.is_hero())
    });
    let mut looter = None;
    let mut looted = 0;
    if let Some(killer) = killer
        && let Some(place) = sim.world.snapshot(id)
    {
        let mut random = rand::rng();
        // What cannot be traded never reaches another player.
        lost.retain(|item| !sim.catalogs.items.rules(&item.key).no_trade);
        let total = lost.len();
        lost.shuffle(&mut random);
        // An odd item goes either way.
        let half = total / 2 + random.random_range(0..=total % 2);
        lost.truncate(half);
        let anchor = sim.world.anchor(id).unwrap_or(place.position);
        let (inventory, mut bag) = common::copy(sim, killer).map_err(anyhow::Error::msg)?;
        for (index, item) in lost.into_iter().enumerate() {
            // A bag with too much on the ground cannot be saved any more.
            if serde_json::to_string(&bag)?.len() > ROOM {
                break;
            }
            bag.serial += 1;
            let uid = bag.serial;
            bag.serial += 1;
            bag.drops.insert(
                bag.serial,
                Drop {
                    item: Some(BagItem { uid, ..item }),
                    region: place.region.clone(),
                    point: scatter(place.position, index),
                    anchor,
                    expires: sim.now_ms + LIFETIME_MS,
                    gold: 0,
                },
            );
            looted += 1;
        }
        if looted > 0 {
            looter = Some((inventory, bag));
        }
    }

    let worn = victim.bag.equipment();
    let killer = looter.as_ref().map(|(inventory, _)| inventory.id);
    settle_death(sim, &mut victim, next, looter).map_err(anyhow::Error::msg)?;

    let mut events = vec![Event::Inventory(InventoryEvent::Changed { id })];
    if victim.bag.equipment() != worn {
        events.push(Event::Inventory(InventoryEvent::EquipmentChanged { id }));
    }
    tell(sim, id, &format!("You died and lost {}.", items(total)));
    if let Some(killer) = killer {
        events.push(Event::Inventory(InventoryEvent::Changed { id: killer }));
        if let Some(hero) = sim.heroes.get_mut(&killer) {
            hero.loot = true;
        }
        let message = format!("You can loot {} for one minute.", items(looted));
        tell(sim, killer, &message);
    }
    Ok(events)
}

/// Remove every item that death takes. The plain sword everyone gets back
/// stays in the hand, so it is neither lost nor worth killing for.
fn strip(bag: &mut Bag, items: &ItemCatalog) -> Vec<BagItem> {
    let mut lost = Vec::new();
    bag.slots.retain(|slot, item| {
        let plain = slot == "main_hand"
            && item.key == "arming_sword"
            && item.tier == 1
            && item.instance_id.is_none();
        let keep = plain || items.rules(&item.key).no_destroy;
        if !keep {
            lost.push(item.clone());
        }
        keep
    });
    // Items dropped just before dying are lost too. Gold on the ground is not.
    bag.drops.retain(|_, drop| {
        if drop
            .item
            .as_ref()
            .is_some_and(|item| items.rules(&item.key).no_destroy)
        {
            return true;
        }
        lost.extend(drop.item.take());
        drop.gold > 0
    });
    lost
}

/// Lay the items out in rings around the body, all within pickup reach.
fn scatter(center: Point, index: usize) -> Point {
    let radius = 700.0 + 500.0 * (index / 8) as f64;
    let angle = std::f64::consts::TAU * (index as f64 + 0.5 * (index / 8) as f64) / 8.0;
    // Reach is three metres and the bag holds five rings at most.
    let radius = radius.min(2_200.0);
    Point::new(
        center.x + (radius * angle.cos()) as i32,
        center.y + (radius * angle.sin()) as i32,
        center.height,
    )
}

fn items(count: usize) -> String {
    format!("{count} item{}", if count == 1 { "" } else { "s" })
}

pub(super) fn tell(sim: &mut Sim, id: i64, message: &str) {
    if let Some(session) = sim.session_for_character(id) {
        let reply = ClientReply {
            conn: session.conn,
            sequence: session.ack,
        };
        common::respond_inventory(sim, id, reply, message);
    }
}
