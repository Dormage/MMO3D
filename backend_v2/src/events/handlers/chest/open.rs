use std::collections::BTreeSet;

use anyhow::Result;
use rand::Rng;

use crate::events::{ChestEvent, CombatEvent, Event, Phase};
use crate::game::models::chest::{Chest, LIFETIME, tier_of};
use crate::game::models::inventory::{Bag, BagItem};
use crate::game::services::resource_flow::ESSENCE;
use crate::protocol::messages::chest_update::ChestUpdate;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(sim: &mut Sim, hero: i64, id: i64) -> Result<Vec<Event>> {
    let tier = sim
        .combat
        .actor(id)
        .filter(|actor| !actor.dead)
        .and_then(|actor| actor.species())
        .and_then(tier_of);
    let Some(tier) = tier else {
        return Ok(Vec::new());
    };
    // Looting is not an attack: drop the target so no swing follows.
    let mut events = vec![Event::Combat(CombatEvent::CancelRequested { actor: hero })];
    if !sim.chests.contains_key(&id) {
        let (chest, essence) = fill(sim, tier);
        events.push(Event::Scheduled {
            at: chest.despawn,
            phase: Phase::Cleanup,
            event: Box::new(Event::Chest(ChestEvent::Despawn { chest: id })),
        });
        if essence > 0
            && let Some(region) = sim.combat.actor(id).and_then(|actor| actor.region.clone())
        {
            sim.resource_flow.farmed(ESSENCE, &region, essence);
        }
        sim.chests.insert(id, chest);
    }
    if let Some(chest) = sim.chests.get_mut(&id) {
        chest.viewers.insert(hero);
    }
    common::send(
        sim,
        hero,
        &ChestUpdate::Contents {
            id,
            chest: &sim.chests[&id],
        },
    );
    Ok(events)
}

/// What the chest's drop table gives, with the crafted item, if any, from the
/// Black Market's stock. Also tells how many essences are in it.
fn fill(sim: &mut Sim, tier: i32) -> (Chest, i32) {
    let catalog = sim.catalogs.items.clone();
    let table = sim
        .catalogs
        .monsters
        .drops()
        .table(&format!("chest_t{tier}"));
    let mut random = rand::rng();
    let mut items = Vec::new();
    // A storage error must not cost the player the whole chest.
    let gear = random.random_range(0.0..100.0) < table.gear.unwrap_or(0.0);
    match gear.then(|| sim.market.take_for_chest(i64::from(tier))) {
        Some(Ok(Some(prize))) => match catalog.definition(&prize.key, prize.tier as i32) {
            Ok(definition) => items.push(BagItem {
                uid: 1,
                key: prize.key,
                tier: prize.tier as i32,
                count: 1,
                definition,
                instance_id: Some(prize.uuid),
                crafted_by: Some(prize.maker),
            }),
            Err(error) => eprintln!("[chest] item {} is unknown: {error}", prize.uuid),
        },
        Some(Err(error)) => eprintln!("[chest] drawing from the market: {error:#}"),
        Some(Ok(None)) | None => {}
    }
    let mut essence = 0;
    for (key, tier, count) in table.roll(tier, &catalog, &mut random) {
        if key == "knowledge_essence" {
            essence += count;
        }
        let uid = items.len() as i64 + 2;
        match Bag::default().mint(&key, tier, count, &catalog) {
            Ok(item) => items.push(BagItem { uid, ..item }),
            Err(error) => eprintln!("[chest] {key}: {error}"),
        }
    }
    let chest = Chest {
        tier,
        opened: sim.tick,
        despawn: sim.tick + LIFETIME,
        gold: table.gold,
        items,
        viewers: BTreeSet::new(),
    };
    (chest, essence)
}
