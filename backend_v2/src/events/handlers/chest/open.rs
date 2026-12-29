use std::collections::BTreeSet;

use anyhow::Result;

use crate::events::{ChestEvent, CombatEvent, Event, Phase};
use crate::game::models::chest::{Chest, LIFETIME, tier_of};
use crate::game::models::inventory::{Bag, BagItem};
use crate::game::services::resource_flow::ESSENCE;
use crate::protocol::messages::chest_update::ChestUpdate;
use crate::sim::state::Sim;

use super::common;

const GOLD: i32 = 5;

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
        let chest = fill(sim, tier);
        events.push(Event::Scheduled {
            at: chest.despawn,
            phase: Phase::Cleanup,
            event: Box::new(Event::Chest(ChestEvent::Despawn { chest: id })),
        });
        if chest
            .items
            .iter()
            .any(|item| item.key == "knowledge_essence")
            && let Some(region) = sim.combat.actor(id).and_then(|actor| actor.region.clone())
        {
            sim.resource_flow.farmed(ESSENCE, &region, 1);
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

/// Gold, one essence, and one crafted item from the Black Market's stock.
fn fill(sim: &mut Sim, tier: i32) -> Chest {
    let catalog = sim.catalogs.items.clone();
    let mut items = Vec::new();
    // A storage error must not cost the player the whole chest.
    match sim.market.take_for_chest(i64::from(tier)) {
        Ok(Some(prize)) => match catalog.definition(&prize.key, prize.tier as i32) {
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
        Ok(None) => {}
        Err(error) => eprintln!("[chest] drawing from the market: {error:#}"),
    }
    match Bag::default().mint("knowledge_essence", 1, 1, &catalog) {
        Ok(essence) => items.push(BagItem { uid: 2, ..essence }),
        Err(error) => eprintln!("[chest] essence: {error}"),
    }
    Chest {
        tier,
        opened: sim.tick,
        despawn: sim.tick + LIFETIME,
        gold: GOLD,
        items,
        viewers: BTreeSet::new(),
    }
}
