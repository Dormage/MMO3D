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

/// Milliseconds the fallen carrier has to walk back for smuggled goods.
const STASH_MS: i64 = 3_600_000;

/// Smuggled goods dropped this close to the body, in millimetres, are part of
/// what the killer finds.
const NEAR_BODY: i64 = 15_000;

/// Saved bags may have 60,000 characters. Loot stops well before that.
const ROOM: usize = 55_000;

/// The fallen hero loses everything worn, carried, or lying on the ground in
/// their name. A player who made the kill may loot a random half; the rest is
/// destroyed. Smuggled goods are never destroyed: a killer may loot all of
/// them, and otherwise they stay where the hero fell. Gold, the bank, auctions, and items that cannot be destroyed are
/// safe, and game masters lose nothing.
pub(super) fn handle(sim: &mut Sim, id: i64, killer: Option<i64>) -> Result<Vec<Event>> {
    if sim.store.role(id)? == GM {
        return Ok(Vec::new());
    }
    let (mut victim, mut next) = common::copy(sim, id).map_err(anyhow::Error::msg)?;
    let place = sim.world.snapshot(id);
    let body = place
        .as_ref()
        .map(|place| (place.region.as_str(), place.position));
    let stash = contraband(&mut next, body, &sim.catalogs.items);
    let mut lost = strip(&mut next, &sim.catalogs.items);
    if lost.is_empty() && stash.is_empty() {
        return Ok(Vec::new());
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
    let goods: i32 = stash.iter().map(|item| item.count).sum();
    if let Some(killer) = killer
        && let Some(place) = place
    {
        let mut random = rand::rng();
        // What cannot be traded never reaches another player.
        lost.retain(|item| !sim.catalogs.items.rules(&item.key).no_trade);
        let total = lost.len();
        lost.shuffle(&mut random);
        // An odd item goes either way.
        let half = total / 2 + random.random_range(0..=total % 2);
        lost.truncate(half);
        lost.splice(0..0, stash);
        let anchor = sim.world.anchor(id).unwrap_or(place.position);
        let (inventory, mut bag) = common::copy(sim, killer).map_err(anyhow::Error::msg)?;
        for (index, item) in lost.into_iter().enumerate() {
            // A bag with too much on the ground cannot be saved any more.
            if serde_json::to_string(&bag)?.len() > ROOM {
                break;
            }
            let point = scatter(place.position, index);
            let expires = sim.now_ms + LIFETIME_MS;
            lay(&mut bag, item, &place.region, point, anchor, expires);
            looted += 1;
        }
        if looted > 0 {
            looter = Some((inventory, bag));
        }
    } else if let Some(place) = place {
        let anchor = sim.world.anchor(id).unwrap_or(place.position);
        let expires = sim.now_ms + STASH_MS;
        for (index, item) in stash.into_iter().enumerate() {
            let point = scatter(place.position, index);
            lay(&mut next, item, &place.region, point, anchor, expires);
        }
    }

    let worn = victim.bag.equipment();
    let killer = looter.as_ref().map(|(inventory, _)| inventory.id);
    settle_death(sim, &mut victim, next, looter).map_err(anyhow::Error::msg)?;

    let mut events = vec![Event::Inventory(InventoryEvent::Changed { id })];
    if victim.bag.equipment() != worn {
        events.push(Event::Inventory(InventoryEvent::EquipmentChanged { id }));
    }
    let mut message = format!("You died and lost {}.", items(total));
    if goods > 0 {
        message += &match killer {
            Some(_) => format!(" Your killer can take all {goods} of your smuggled goods."),
            None => format!(" Your {goods} smuggled goods stay where you fell for an hour."),
        };
    }
    tell(sim, id, &message);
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

/// Take the smuggled goods out of the bag, and those dropped beside the body.
/// What lies elsewhere from an earlier death stays there.
fn contraband(bag: &mut Bag, body: Option<(&str, Point)>, items: &ItemCatalog) -> Vec<BagItem> {
    let mut found = Vec::new();
    bag.slots.retain(|_, item| {
        let goods = items.rules(&item.key).contraband;
        if goods {
            found.push(item.clone());
        }
        !goods
    });
    bag.drops.retain(|_, drop| {
        let goods = drop
            .item
            .as_ref()
            .is_some_and(|item| items.rules(&item.key).contraband);
        let near = body.is_some_and(|(region, point)| {
            let (dx, dy) = (
                i64::from(drop.point.x - point.x),
                i64::from(drop.point.y - point.y),
            );
            drop.region == region && dx * dx + dy * dy <= NEAR_BODY * NEAR_BODY
        });
        if goods && near {
            found.extend(drop.item.take());
        }
        !(goods && near) || drop.gold > 0
    });
    found
}

fn lay(bag: &mut Bag, item: BagItem, region: &str, point: Point, anchor: Point, expires: i64) {
    bag.serial += 1;
    let uid = bag.serial;
    bag.serial += 1;
    bag.drops.insert(
        bag.serial,
        Drop {
            item: Some(BagItem { uid, ..item }),
            region: region.to_string(),
            point,
            anchor,
            expires,
            gold: 0,
        },
    );
}

/// Remove every item that death takes.
fn strip(bag: &mut Bag, items: &ItemCatalog) -> Vec<BagItem> {
    let mut lost = Vec::new();
    bag.slots.retain(|_, item| {
        let keep = items.rules(&item.key).no_destroy;
        if !keep {
            lost.push(item.clone());
        }
        keep
    });
    // Items dropped just before dying are lost too. Gold on the ground is not.
    bag.drops.retain(|_, drop| {
        if drop.item.as_ref().is_some_and(|item| {
            let rules = items.rules(&item.key);
            rules.no_destroy || rules.contraband
        }) {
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
