use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryEvent, QuestEvent};
use crate::game::models::inventory::Drop;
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

/// Milliseconds before an unclaimed monster drop is deleted.
const LIFETIME_MS: i64 = 30_000;

/// Monsters drop Knowledge Essence and bosses a Primordial Shard. Crafted gear
/// only comes out of treasure chests.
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
    let boss = BOSSES.contains(&species.as_str());
    let (key, tier) = if boss {
        ("primordial_shard", 6)
    } else {
        ("knowledge_essence", 1)
    };
    let item = next
        .mint(key, tier, 1, &sim.catalogs.items)
        .map_err(anyhow::Error::msg)?;
    let gold = match species.as_str() {
        "veyl" => 235,
        "ossivar" => 160,
        "kharoz" | "vorrakh" | "orivane" => 155,
        "eclipse_seraph" => 120,
        "azure_dragon" => 70,
        "prismarch" => 45,
        _ => 5,
    };
    next.serial += 1;
    next.drops.insert(
        next.serial,
        Drop {
            item: Some(item),
            region: player.region.clone(),
            point,
            anchor,
            expires: sim.now_ms + LIFETIME_MS,
            gold,
        },
    );
    let audit_reason = if boss { "boss_loot" } else { "monster_loot" };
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
