use std::collections::BTreeMap;
use std::sync::Arc;

use serde_json::json;

use crate::events::handlers::combat::tests::sim as empty_sim;
use crate::events::handlers::dispatch;
use crate::events::{
    ChestEvent, CombatEvent, Engine, Event, InventoryEvent, InventoryRequest, Metrics,
};
use crate::game::combat::state::actor::Combatant;
use crate::game::models::chest::LIFETIME;
use crate::game::models::inventory::{Bag, market_type};
use crate::game::models::nav::Point;
use crate::game::services::inventory;
use crate::sim::state::Sim;
use crate::storage::market::Sale;

const CHEST: i64 = 900;

/// Run `events` and everything they cause up to the current tick. Later
/// timers stay in the returned engine.
fn run(sim: &mut Sim, engine: &mut Engine, events: Vec<Event>) {
    for event in events {
        engine.enqueue(event);
    }
    engine.drain(sim.tick, &mut |event| dispatch(sim, event));
}

fn engine() -> Engine {
    Engine::new(Arc::new(Metrics::disabled()))
}

/// A saved character standing at the origin with an empty bag.
fn hero(sim: &mut Sim, name: &str) -> i64 {
    sim.store
        .create_admin_account(name, Some("password"), Some(name))
        .unwrap();
    let id: i64 = sim
        .store
        .connect()
        .unwrap()
        .query_row("SELECT id FROM characters WHERE name=?1", [name], |row| {
            row.get(0)
        })
        .unwrap();
    let mut bag = Bag::default();
    let sword = bag.mint("arming_sword", 1, 1, &sim.catalogs.items).unwrap();
    bag.slots.insert("main_hand".to_string(), sword);
    sim.store
        .inventory(id, &serde_json::to_string(&bag).unwrap())
        .unwrap();
    inventory::load(sim, id).unwrap();
    sim.combat
        .insert_actor(Combatant::new_hero(id, name, Some(Point::new(0, 0, 0))));
    id
}

/// Craft an item and sell it to the black market.
fn stock(sim: &mut Sim, id: i64, uuid: &str, key: &str, tier: i32) {
    let catalog = sim.catalogs.items.clone();
    let (mut bag, mut next) = inventory::copy(sim, id).unwrap();
    let mut item = next.mint(key, tier, 1, &catalog).unwrap();
    item.instance_id = Some(uuid.to_string());
    item.crafted_by = Some("Scout".to_string());
    next.slots.insert("30".to_string(), item);
    inventory::commit(sim, &mut bag, next, "craft", None).unwrap();
    let market_type = market_type(&catalog, key, tier).unwrap();
    let slot = BTreeMap::from([("30".to_string(), market_type.clone())]);
    let price = sim.market.quotes(&slot).unwrap()["30"];
    let mut next = bag.bag.clone();
    next.slots.shift_remove("30");
    let sale = Sale {
        market_type,
        uuid: uuid.to_string(),
        price,
    };
    inventory::commit(sim, &mut bag, next, "black_market_sale", Some(sale)).unwrap();
}

fn place(sim: &mut Sim, tier: i32) {
    let species = format!("chest_t{tier}");
    let definition = sim.catalogs.combat.monster(&species).unwrap().clone();
    sim.combat.insert_actor(Combatant::from_monster(
        CHEST,
        &definition,
        Some(Point::new(1000, 0, 0)),
    ));
}

fn open(hero: i64) -> Vec<Event> {
    vec![Event::Chest(ChestEvent::Open { hero, chest: CHEST })]
}

fn request(sim: &Sim, id: i64) -> InventoryRequest {
    InventoryRequest {
        id,
        combat: 0,
        rev: Some(sim.inventories[&id].bag.rev),
        reply: None,
    }
}

fn take_all(sim: &Sim, id: i64) -> Vec<Event> {
    vec![Event::Chest(ChestEvent::TakeAll {
        request: request(sim, id),
        chest: CHEST,
    })]
}

fn take(sim: &Sim, id: i64, uid: i64, dest: &str) -> Vec<Event> {
    vec![Event::Chest(ChestEvent::Take {
        request: request(sim, id),
        chest: CHEST,
        uid,
        dest: dest.to_string(),
    })]
}

fn holds(sim: &Sim, id: i64, uuid: &str) -> bool {
    sim.inventories[&id]
        .bag
        .slots
        .values()
        .any(|item| item.instance_id.as_deref() == Some(uuid))
}

/// Owner, pool membership, and last history reason.
fn record(sim: &Sim, uuid: &str) -> (Option<i64>, bool, String) {
    sim.store
        .connect()
        .unwrap()
        .query_row(
            "SELECT owner_id,
                    EXISTS(SELECT 1 FROM market_pool WHERE instance_id=i.id),
                    (SELECT reason FROM item_ownership WHERE instance_id=i.id
                     ORDER BY sequence DESC LIMIT 1)
             FROM item_instances i WHERE id=?1",
            [uuid],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .unwrap()
}

fn prize(sim: &Sim) -> Option<String> {
    sim.chests[&CHEST]
        .items
        .iter()
        .find_map(|item| item.instance_id.clone())
}

#[test]
fn a_chest_holds_the_best_stock_of_its_tier_or_lower() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "low", "katana", 1);
    stock(&mut sim, scout, "middle", "katana", 3);
    stock(&mut sim, scout, "high", "katana", 6);
    place(&mut sim, 4);
    run(&mut sim, &mut engine(), open(scout));
    assert_eq!(prize(&sim).as_deref(), Some("middle"));
    let chest = &sim.chests[&CHEST];
    assert_eq!((chest.gold, chest.items.len()), (5, 2));
    assert_eq!(chest.items[1].key, "knowledge_essence");
    assert_eq!(
        record(&sim, "middle"),
        (None, false, "chest_opened".to_string())
    );
    assert!(record(&sim, "low").1 && record(&sim, "high").1);

    // Opening again shows the same contents and draws nothing.
    run(&mut sim, &mut engine(), open(scout));
    assert_eq!(prize(&sim).as_deref(), Some("middle"));
    assert!(record(&sim, "low").1);
}

#[test]
fn without_fitting_stock_there_is_no_gear() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "high", "katana", 6);
    place(&mut sim, 2);
    run(&mut sim, &mut engine(), open(scout));
    assert_eq!(prize(&sim), None);
    assert!(record(&sim, "high").1);
}

#[test]
fn an_emptied_chest_despawns_at_once() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "blade", "katana", 3);
    place(&mut sim, 3);
    let mut engine = engine();
    run(&mut sim, &mut engine, open(scout));
    assert!(!sim.combat.actor(CHEST).unwrap().dead);
    let gold = sim.inventories[&scout].bag.gold;
    let events = take_all(&sim, scout);
    run(&mut sim, &mut engine, events);

    assert!(holds(&sim, scout, "blade"));
    assert_eq!(sim.inventories[&scout].bag.gold, gold + 5);
    assert_eq!(
        record(&sim, "blade"),
        (Some(scout), false, "chest_loot".to_string())
    );
    assert!(!sim.chests.contains_key(&CHEST));
    assert!(sim.combat.actor(CHEST).unwrap().dead);
    // The timer of the emptied chest must not touch anything later.
    sim.tick += LIFETIME;
    run(&mut sim, &mut engine, Vec::new());
    assert!(holds(&sim, scout, "blade"));
    assert!(
        sim.inventories[&scout].bag.drops.is_empty(),
        "no extra loot"
    );
}

#[test]
fn leftovers_are_destroyed_one_minute_after_opening() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "blade", "katana", 3);
    place(&mut sim, 3);
    let mut engine = engine();
    run(&mut sim, &mut engine, open(scout));
    let events = take(&sim, scout, 0, "");
    run(&mut sim, &mut engine, events);
    // Closing and opening again does not restart the minute.
    sim.tick += LIFETIME - 1;
    run(&mut sim, &mut engine, open(scout));
    assert!(sim.chests.contains_key(&CHEST));

    sim.tick += 1;
    run(&mut sim, &mut engine, Vec::new());
    assert!(!sim.chests.contains_key(&CHEST));
    assert!(sim.combat.actor(CHEST).unwrap().dead);
    assert_eq!(
        record(&sim, "blade"),
        (None, false, "chest_expired".to_string())
    );
    assert!(sim.market.take_for_chest(6).unwrap().is_none());
    let events = take_all(&sim, scout);
    run(&mut sim, &mut engine, events);
    assert!(!holds(&sim, scout, "blade"));
}

#[test]
fn an_item_goes_to_the_first_taker_only() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    let friend = hero(&mut sim, "Friend");
    stock(&mut sim, scout, "blade", "katana", 3);
    place(&mut sim, 3);
    let mut engine = engine();
    run(&mut sim, &mut engine, open(scout));
    run(&mut sim, &mut engine, open(friend));
    let events = take(&sim, friend, 1, "7");
    run(&mut sim, &mut engine, events);
    let events = take(&sim, scout, 1, "");
    run(&mut sim, &mut engine, events);
    assert_eq!(
        sim.inventories[&friend].bag.slots["7"]
            .instance_id
            .as_deref(),
        Some("blade")
    );
    assert!(!holds(&sim, scout, "blade"));
}

#[test]
fn distance_a_full_bag_and_a_stale_bag_block_the_loot() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "blade", "katana", 3);
    place(&mut sim, 3);
    let mut engine = engine();
    run(&mut sim, &mut engine, open(scout));

    sim.combat.actor_mut(scout).unwrap().point = Some(Point::new(20_000, 0, 0));
    let events = take_all(&sim, scout);
    run(&mut sim, &mut engine, events);
    assert_eq!(sim.chests[&CHEST].entries(), 3, "out of reach");
    sim.combat.actor_mut(scout).unwrap().point = Some(Point::new(0, 0, 0));

    let mut events = take_all(&sim, scout);
    if let Event::Chest(ChestEvent::TakeAll { request, .. }) = &mut events[0] {
        request.rev = Some(0);
    }
    run(&mut sim, &mut engine, events);
    assert_eq!(sim.chests[&CHEST].entries(), 3, "stale bag");

    let catalog = sim.catalogs.items.clone();
    let (mut bag, mut next) = inventory::copy(&mut sim, scout).unwrap();
    for slot in 0..crate::content::items::BAG {
        let ring = next.mint("mossbound_ring", 1, 1, &catalog).unwrap();
        next.slots.insert(slot.to_string(), ring);
    }
    inventory::commit(&mut sim, &mut bag, next, "admin_give", None).unwrap();
    let events = take_all(&sim, scout);
    run(&mut sim, &mut engine, events);
    assert_eq!(sim.chests[&CHEST].items.len(), 2, "only the gold fits");
    assert_eq!(sim.chests[&CHEST].gold, 0);
    let events = take(&sim, scout, 1, "3");
    run(&mut sim, &mut engine, events);
    assert_eq!(prize(&sim).as_deref(), Some("blade"), "slot is taken");
}

#[test]
fn removing_the_actor_destroys_the_contents() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "blade", "katana", 3);
    place(&mut sim, 3);
    let mut engine = engine();
    run(&mut sim, &mut engine, open(scout));
    run(
        &mut sim,
        &mut engine,
        vec![Event::Combat(CombatEvent::MonsterRemove { actor: CHEST })],
    );
    assert!(sim.chests.is_empty());
    assert_eq!(record(&sim, "blade").2, "chest_expired");
}

#[test]
fn death_destroys_about_half_of_the_items() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    let catalog = sim.catalogs.items.clone();
    let mut lost = 0;
    let mut swords = 0;
    for round in 0..40 {
        let (mut bag, mut next) = inventory::copy(&mut sim, scout).unwrap();
        next.slots.clear();
        next.gold = 70;
        for slot in 0..19 {
            let mut item = next.mint("katana", 1, 1, &catalog).unwrap();
            item.instance_id = Some(format!("{round}-{slot}"));
            item.crafted_by = Some("Scout".to_string());
            let slot = if slot == 18 {
                "main_hand".to_string()
            } else {
                slot.to_string()
            };
            next.slots.insert(slot, item);
        }
        let tool = next.mint("venom_extractor", 1, 1, &catalog).unwrap();
        next.slots.insert("30".to_string(), tool);
        inventory::commit(&mut sim, &mut bag, next, "craft", None).unwrap();
        run(
            &mut sim,
            &mut engine(),
            vec![Event::Inventory(InventoryEvent::DeathPenalty { id: scout })],
        );
        let bag = &sim.inventories[&scout].bag;
        assert!(bag.slots.contains_key("30") && bag.gold == 70);
        swords += i32::from(bag.slots["main_hand"].instance_id.is_none());
        for slot in 0..19 {
            let uuid = format!("{round}-{slot}");
            if !holds(&sim, scout, &uuid) {
                lost += 1;
                assert_eq!(record(&sim, &uuid), (None, false, "death".to_string()));
            }
        }
    }
    // 760 rolls: five standard deviations around one half.
    assert!((311..=449).contains(&lost), "{lost} of 760 lost");
    assert!(swords > 0, "a lost weapon is replaced by a plain sword");
}

#[test]
fn an_arena_death_costs_nothing() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    let rev = sim.inventories[&scout].bag.rev;
    sim.combat.actor_mut(scout).unwrap().arena_match = Some(1);
    let events = dispatch(
        &mut sim,
        Event::Combat(CombatEvent::Defeated {
            actor: scout,
            killer: None,
            from_effect: false,
        }),
    )
    .unwrap();
    assert!(!penalised(&events));
    assert_eq!(sim.inventories[&scout].bag.rev, rev);

    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    let events = dispatch(
        &mut sim,
        Event::Combat(CombatEvent::Defeated {
            actor: scout,
            killer: None,
            from_effect: false,
        }),
    )
    .unwrap();
    assert!(penalised(&events));
}

fn penalised(events: &[Event]) -> bool {
    events
        .iter()
        .any(|event| matches!(event, Event::Inventory(InventoryEvent::DeathPenalty { .. })))
}

#[test]
fn monsters_drop_essence_and_bosses_a_shard_for_thirty_seconds() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    stock(&mut sim, scout, "blade", "katana", 3);
    let _ = sim.world.spawn(scout, "wetlands");
    let point = Point::new(0, 0, 0);
    for species in ["rimefang", "bog_lurker"] {
        run(
            &mut sim,
            &mut engine(),
            vec![Event::Inventory(InventoryEvent::MonsterLoot {
                id: scout,
                species: species.to_string(),
                point,
                anchor: point,
            })],
        );
    }
    let drops: Vec<_> = sim.inventories[&scout].bag.drops.values().collect();
    let keys: Vec<_> = drops
        .iter()
        .map(|drop| drop.item.as_ref().unwrap().key.as_str())
        .collect();
    assert_eq!(keys, ["primordial_shard", "knowledge_essence"]);
    assert!(drops.iter().all(|drop| drop.expires == sim.now_ms + 30_000));
    assert!(record(&sim, "blade").1, "bosses leave the stock alone");
}
