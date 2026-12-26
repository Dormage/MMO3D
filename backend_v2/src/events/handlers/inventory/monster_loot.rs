use anyhow::Result;
use rand::Rng;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryEvent, QuestEvent};
use crate::game::models::inventory::{BagItem, Drop};
use crate::game::models::nav::Point;
use crate::game::services::quest::Cause;
use crate::sim::state::Sim;

const BOSSES: [&str; 11] = [
    "orivane",
    "veyl",
    "kharoz",
    "vorrakh",
    "ossivar",
    "prismarch",
    "azure_dragon",
    "eclipse_seraph",
    "rimefang",
    "vesperion",
    "black_dragon",
];

/// Java `InventoryService.defeat`: mint the species reward, draw a boss prize
/// when applicable, and place the loot in the killer's bag as timed drops.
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
    let mut items = Vec::new();
    let mut gold = 5;
    let mut random = rand::rng();
    match species.as_str() {
        "veyl" => gold = 235,
        "kharoz" | "vorrakh" | "orivane" => {
            gold = 155;
            items.push(
                next.mint("solar_thread", 6, 1, &sim.catalogs.items)
                    .map_err(anyhow::Error::msg)?,
            );
        }
        "ossivar" => gold = 160,
        "prismarch" => {
            gold = 45;
            items.push(
                next.mint("prism_shard", 4, 1, &sim.catalogs.items)
                    .map_err(anyhow::Error::msg)?,
            );
        }
        "azure_dragon" => {
            gold = 70;
            items.push(
                next.mint("azure_scale", 5, 1, &sim.catalogs.items)
                    .map_err(anyhow::Error::msg)?,
            );
        }
        "eclipse_seraph" => {
            gold = 120;
            items.push(
                next.mint("solar_thread", 6, 1, &sim.catalogs.items)
                    .map_err(anyhow::Error::msg)?,
            );
        }
        "forest_wolf" => {
            if random.random::<f64>() < 0.7 {
                let count = random.random_range(1..3);
                items.push(
                    next.mint("straight_guard", 1, count, &sim.catalogs.items)
                        .map_err(anyhow::Error::msg)?,
                );
            }
            if random.random::<f64>() < 0.02 {
                items.push(
                    next.mint("longblade_spine", 1, 1, &sim.catalogs.items)
                        .map_err(anyhow::Error::msg)?,
                );
            }
        }
        "goblin" => {
            if random.random::<f64>() < 0.6 {
                let count = random.random_range(1..4);
                items.push(
                    next.mint("razor_fang", 1, count, &sim.catalogs.items)
                        .map_err(anyhow::Error::msg)?,
                );
            }
        }
        _ => {}
    }
    let mut audit_reason = "monster_loot";
    if BOSSES.contains(&species.as_str()) {
        if let Some(prize) = sim.market.draw()? {
            audit_reason = "boss_loot";
            next.serial += 1;
            let item = BagItem {
                uid: next.serial,
                key: prize.key.clone(),
                tier: prize.tier as i32,
                count: 1,
                definition: sim
                    .catalogs
                    .items
                    .definition(&prize.key, prize.tier as i32)
                    .map_err(anyhow::Error::msg)?,
                instance_id: Some(prize.uuid),
                crafted_by: (!prize.maker.is_empty()).then_some(prize.maker),
            };
            items.push(item);
        }
    }
    items.push(
        next.mint("knowledge_essence", 1, 1, &sim.catalogs.items)
            .map_err(anyhow::Error::msg)?,
    );
    for item in items {
        next.serial += 1;
        next.drops.insert(
            next.serial,
            Drop {
                item: Some(item),
                region: player.region.clone(),
                point,
                anchor,
                expires: sim.now_ms + 90_000,
                gold,
            },
        );
        gold = 0;
    }
    common::commit(sim, &mut inventory, next, audit_reason, None).map_err(anyhow::Error::msg)?;
    if let Some(hero) = sim.heroes.get_mut(&id) {
        hero.loot = true;
    }
    Ok(vec![
        Event::Inventory(InventoryEvent::Changed { id }),
        Event::Quest(QuestEvent::Progress {
            id,
            cause: Cause::Kill,
            target: species,
            tier: None,
            quantity: 1,
        }),
    ])
}
