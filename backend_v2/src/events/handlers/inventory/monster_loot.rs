use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryEvent, QuestEvent};
use crate::game::models::inventory::Drop;
use crate::game::models::nav::Point;
use crate::game::services::population::drops_essence;
use crate::game::services::quest::Cause;
use crate::game::services::resource_flow::ESSENCE;
use crate::sim::state::Sim;

/// Milliseconds before an unclaimed monster drop is deleted.
const LIFETIME_MS: i64 = 30_000;

const ESSENCE_ITEM: &str = "knowledge_essence";

/// Roll the monster's drop table for one player. Crafted gear only comes out
/// of treasure chests.
pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    species: String,
    point: Point,
    anchor: Point,
) -> Result<Vec<Event>> {
    let (mut inventory, mut next) = common::copy(sim, id).map_err(anyhow::Error::msg)?;
    let player = sim
        .world
        .snapshot(id)
        .ok_or_else(|| anyhow::anyhow!("character {id} is not in the world"))?;
    let table = sim.catalogs.monsters.drops().table(&species);
    let tier = sim
        .catalogs
        .combat
        .roster()
        .row(&species)
        .map_or(1, |row| row.tier);
    let found = table.roll(tier, &sim.catalogs.items, &mut rand::rng());
    let killed = Event::Quest(QuestEvent::Progress {
        id,
        cause: Cause::Kill,
        target: species.clone(),
        tier: None,
        quantity: 1,
    });
    if found.is_empty() && table.gold == 0 {
        return Ok(vec![killed]);
    }
    let mut essence = 0;
    let mut items = Vec::new();
    for (key, tier, count) in found {
        if key == ESSENCE_ITEM {
            essence += count;
        }
        let item = next
            .mint(&key, tier, count, &sim.catalogs.items)
            .map_err(anyhow::Error::msg)?;
        items.push(Some(item));
    }
    if items.is_empty() {
        items.push(None);
    }
    let mut gold = table.gold;
    for item in items {
        next.serial += 1;
        next.drops.insert(
            next.serial,
            Drop {
                item,
                region: player.region.clone(),
                point,
                anchor,
                expires: sim.now_ms + LIFETIME_MS,
                // All of it lies with the first item.
                gold: std::mem::take(&mut gold),
            },
        );
    }
    let boss = !drops_essence(&species);
    let audit_reason = if boss { "boss_loot" } else { "monster_loot" };
    common::commit(sim, &mut inventory, next, audit_reason, None).map_err(anyhow::Error::msg)?;
    if essence > 0 {
        sim.resource_flow.farmed(ESSENCE, &player.region, essence);
    }
    if let Some(hero) = sim.heroes.get_mut(&id) {
        hero.loot = true;
    }
    Ok(vec![
        Event::Inventory(InventoryEvent::Changed { id }),
        killed,
    ])
}

/// A hundred years, for a drop that must not disappear.
const KEPT_MS: i64 = 100 * 365 * 86_400_000;

/// Relics are unique per character. Only use a personal ground drop when
/// neither the bag nor the private bank has room for the trophy.
pub(super) fn relic(
    sim: &mut Sim,
    id: i64,
    species: String,
    point: Point,
    anchor: Point,
) -> Result<Vec<Event>> {
    use crate::game::models::inventory::{BAG, BANK, free};

    if drops_essence(&species) {
        return Ok(Vec::new());
    }
    let Some(player) = sim.world.snapshot(id) else {
        return Ok(Vec::new());
    };
    let region = player.region.clone();
    let key = format!("relic_{species}");
    let (mut inventory, mut next) = common::copy(sim, id).map_err(anyhow::Error::msg)?;
    if next
        .slots
        .values()
        .chain(next.vault.values())
        .chain(next.drops.values().filter_map(|drop| drop.item.as_ref()))
        .any(|item| item.key == key)
    {
        return Ok(Vec::new());
    }
    let grade = sim
        .catalogs
        .items
        .gear_tier(&key, 6)
        .ok_or_else(|| anyhow::anyhow!("Missing relic {key}"))?;
    let item = next
        .mint(&key, 6, 1, &sim.catalogs.items)
        .map_err(anyhow::Error::msg)?;
    let destination = if let Ok(slot) = free(&next.slots, BAG) {
        next.slots.insert(slot, item);
        "in your bag"
    } else if let Ok(slot) = free(&next.vault, BANK) {
        next.vault.insert(slot, item);
        "in your bank"
    } else {
        let kept = sim.catalogs.items.rules(&key).no_destroy;
        next.serial += 1;
        next.drops.insert(
            next.serial,
            Drop {
                item: Some(item),
                region,
                point,
                anchor,
                expires: sim.now_ms + if kept { KEPT_MS } else { 300_000 },
                gold: 0,
            },
        );
        if let Some(hero) = sim.heroes.get_mut(&id) {
            hero.loot = true;
        }
        if kept {
            "on the ground until you pick it up"
        } else {
            "on the ground for 5 minutes"
        }
    };
    common::commit(sim, &mut inventory, next, "boss_relic", None).map_err(anyhow::Error::msg)?;
    super::death_penalty::tell(
        sim,
        id,
        &format!("Boss relic! {} is {destination}.", grade.name),
    );
    Ok(vec![Event::Inventory(InventoryEvent::Changed { id })])
}
