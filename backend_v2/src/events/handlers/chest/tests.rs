use crate::content::drops::DropTable;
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
use crate::game::models::inventory::{Bag, Drop, market_type};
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
        unrecorded: false,
    };
    inventory::commit(sim, &mut bag, next, "black_market_sale", Some(sale)).unwrap();
}

fn place(sim: &mut Sim, tier: i32) {
    // Leave nothing to luck.
    drop_only(sim, &format!("chest_t{tier}"), |table| {
        table.items.iter_mut().for_each(|row| row.chance = 100.0);
    });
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

/// Change what a monster or chest drops.
fn drop_only(sim: &mut Sim, species: &str, change: impl Fn(&mut DropTable)) {
    let old = sim.catalogs.clone();
    let mut drops = old.monsters.drops().clone();
    let mut table = drops.table(species);
    change(&mut table);
    drops.set(species, table);
    sim.catalogs = std::sync::Arc::new(crate::content::Catalogs {
        combat: old.combat.clone(),
        items: old.items.clone(),
        monsters: std::sync::Arc::new(old.monsters.with_drops(drops)),
        quests: old.quests.clone(),
    });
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
    assert_eq!((chest.gold, chest.items.len()), (5, 3));
    assert_eq!(chest.items[1].key, "knowledge_essence");
    assert!(sim.catalogs.items.is_special(&chest.items[2].key));
    assert_eq!(chest.items[2].tier, 4);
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
    assert_eq!(sim.chests[&CHEST].entries(), 4, "out of reach");
    sim.combat.actor_mut(scout).unwrap().point = Some(Point::new(0, 0, 0));

    let mut events = take_all(&sim, scout);
    if let Event::Chest(ChestEvent::TakeAll { request, .. }) = &mut events[0] {
        request.rev = Some(0);
    }
    run(&mut sim, &mut engine, events);
    assert_eq!(sim.chests[&CHEST].entries(), 4, "stale bag");

    let catalog = sim.catalogs.items.clone();
    let (mut bag, mut next) = inventory::copy(&mut sim, scout).unwrap();
    for slot in 0..crate::content::items::BAG {
        let ring = next.mint("mossbound_ring", 1, 1, &catalog).unwrap();
        next.slots.insert(slot.to_string(), ring);
    }
    inventory::commit(&mut sim, &mut bag, next, "admin_give", None).unwrap();
    let events = take_all(&sim, scout);
    run(&mut sim, &mut engine, events);
    assert_eq!(sim.chests[&CHEST].items.len(), 3, "only the gold fits");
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

/// Give `id` 18 crafted items in the bag, a crafted weapon, a stack, an item
/// on the ground, the quest tool, and some gold.
fn load_up(sim: &mut Sim, id: i64, owner: &str) {
    let catalog = sim.catalogs.items.clone();
    let (mut bag, mut next) = inventory::copy(sim, id).unwrap();
    let mut crafted = |next: &mut Bag, uuid: String| {
        let mut item = next.mint("katana", 2, 1, &catalog).unwrap();
        item.instance_id = Some(uuid);
        item.crafted_by = Some(owner.to_string());
        item
    };
    next.slots.clear();
    for slot in 0..18 {
        let item = crafted(&mut next, format!("{owner}-{slot}"));
        next.slots.insert(slot.to_string(), item);
    }
    let weapon = crafted(&mut next, format!("{owner}-18"));
    next.slots.insert("main_hand".to_string(), weapon);
    let ground = crafted(&mut next, format!("{owner}-19"));
    next.serial += 1;
    next.drops.insert(
        next.serial,
        Drop {
            item: Some(ground),
            region: "wetlands".to_string(),
            point: Point::new(0, 0, 0),
            anchor: Point::new(0, 0, 0),
            expires: sim.now_ms + 90_000,
            gold: 0,
        },
    );
    let essence = next.mint("knowledge_essence", 1, 7, &catalog).unwrap();
    next.slots.insert("20".to_string(), essence);
    let tool = next.mint("venom_extractor", 1, 1, &catalog).unwrap();
    next.slots.insert("30".to_string(), tool);
    let banked = next.mint("katana", 3, 1, &catalog).unwrap();
    next.vault.insert("0".to_string(), banked);
    next.gold = 70;
    inventory::commit(sim, &mut bag, next, "craft", None).unwrap();
}

fn die(sim: &mut Sim, id: i64, killer: Option<i64>) {
    run(
        sim,
        &mut engine(),
        vec![Event::Inventory(InventoryEvent::DeathPenalty {
            id,
            killer,
        })],
    );
}

fn assert_naked(sim: &Sim, id: i64) {
    let bag = &sim.inventories[&id].bag;
    let mut slots: Vec<_> = bag
        .slots
        .iter()
        .map(|(s, i)| (&s[..], &i.key[..]))
        .collect();
    slots.sort_unstable();
    assert_eq!(slots, [("30", "venom_extractor")]);
    assert!(bag.drops.is_empty());
    assert_eq!((bag.gold, bag.vault.len()), (70, 1));
}

#[test]
fn a_monster_kill_destroys_everything_but_gold_and_the_bank() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    load_up(&mut sim, scout, "Scout");
    place(&mut sim, 1);
    die(&mut sim, scout, Some(CHEST));
    assert_naked(&sim, scout);
    for index in 0..20 {
        let uuid = format!("Scout-{index}");
        assert_eq!(record(&sim, &uuid), (None, false, "death".to_string()));
    }
    // Dying again with nothing left costs nothing.
    let rev = sim.inventories[&scout].bag.rev;
    die(&mut sim, scout, None);
    assert_eq!(sim.inventories[&scout].bag.rev, rev);
}

#[test]
fn a_player_kill_leaves_a_random_half_for_the_killer_alone() {
    let mut picks = std::collections::BTreeSet::new();
    let mut sizes = std::collections::BTreeSet::new();
    for _ in 0..12 {
        let mut sim = empty_sim();
        let scout = hero(&mut sim, "Scout");
        let rogue = hero(&mut sim, "Rogue");
        load_up(&mut sim, scout, "Scout");
        let _ = sim.world.spawn(scout, "wetlands");
        let _ = sim.world.spawn(rogue, "wetlands");
        die(&mut sim, scout, Some(rogue));
        assert_naked(&sim, scout);

        // 20 crafted items and one stack: 21 in all, so 10 or 11 are left.
        let bag = &sim.inventories[&rogue].bag;
        let count = bag.drops.len();
        sizes.insert(count);
        let mut uids = std::collections::BTreeSet::new();
        for drop in bag.drops.values() {
            assert_eq!(drop.expires, sim.now_ms + 60_000);
            assert!(uids.insert(drop.item.as_ref().unwrap().uid));
        }
        let looted: Vec<bool> = (0..20)
            .map(|index| {
                let uuid = format!("Scout-{index}");
                let there = bag.drops.values().any(|drop| {
                    drop.item.as_ref().unwrap().instance_id.as_deref() == Some(&uuid[..])
                });
                let expected = if there {
                    (Some(rogue), false, "player_kill".to_string())
                } else {
                    (None, false, "death".to_string())
                };
                assert_eq!(record(&sim, &uuid), expected);
                there
            })
            .collect();
        picks.insert(looted);

        // Everything is in reach from where the body fell.
        let request = request(&sim, rogue);
        run(
            &mut sim,
            &mut engine(),
            vec![Event::Inventory(InventoryEvent::PickupNearby { request })],
        );
        let bag = &sim.inventories[&rogue].bag;
        assert!(bag.drops.is_empty());
        assert_eq!(bag.slots.len(), 1 + count);
    }
    assert!(picks.len() > 1, "the half is random");
    assert!(
        sizes.iter().all(|size| [10, 11].contains(size)),
        "{sizes:?}"
    );
}

#[test]
fn a_killer_can_take_all_smuggled_goods() {
    for _ in 0..6 {
        let mut sim = empty_sim();
        let scout = hero(&mut sim, "Scout");
        let rogue = hero(&mut sim, "Rogue");
        let _ = sim.world.spawn(scout, "wetlands");
        let _ = sim.world.spawn(rogue, "wetlands");
        let catalog = sim.catalogs.items.clone();
        let (mut inventory, mut next) = inventory::copy(&mut sim, scout).unwrap();
        next.slots.clear();
        for slot in 0..35 {
            let item = next.mint("white_powder", 1, 1, &catalog).unwrap();
            next.slots.insert(slot.to_string(), item);
        }
        inventory::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        let (mut inventory, mut next) = inventory::copy(&mut sim, rogue).unwrap();
        next.slots.clear();
        inventory::commit(&mut sim, &mut inventory, next, "test", None).unwrap();

        die(&mut sim, scout, Some(rogue));
        let bag = &sim.inventories[&scout].bag;
        assert!(bag.slots.is_empty() && bag.drops.is_empty());
        let request = request(&sim, rogue);
        run(
            &mut sim,
            &mut engine(),
            vec![Event::Inventory(InventoryEvent::PickupNearby { request })],
        );
        let bag = &sim.inventories[&rogue].bag;
        assert!(bag.drops.is_empty());
        assert_eq!(bag.slots.len(), 35);
        assert!(bag.slots.values().all(|item| item.key == "white_powder"));
    }
}

#[test]
fn a_killer_never_loots_what_cannot_be_traded_or_destroyed() {
    for _ in 0..8 {
        let mut sim = empty_sim();
        let scout = hero(&mut sim, "Scout");
        let rogue = hero(&mut sim, "Rogue");
        load_up(&mut sim, scout, "Scout");
        let catalog = sim.catalogs.items.clone();
        let rules = crate::content::items::ItemRules {
            no_trade: true,
            ..Default::default()
        };
        catalog.set_test_rules("knowledge_essence", rules);
        let (mut bag, mut next) = inventory::copy(&mut sim, scout).unwrap();
        for (slot, key) in [("back", "relic_kharoz"), ("31", "relic_veyl")] {
            let wings = next.mint(key, 6, 1, &catalog).unwrap();
            next.slots.insert(slot.to_string(), wings);
        }
        inventory::commit(&mut sim, &mut bag, next, "gift", None).unwrap();
        let _ = sim.world.spawn(scout, "wetlands");
        let _ = sim.world.spawn(rogue, "wetlands");
        die(&mut sim, scout, Some(rogue));
        let slots = &sim.inventories[&scout].bag.slots;
        assert_eq!(slots["back"].key, "relic_kharoz");
        assert_eq!(slots["31"].key, "relic_veyl");
        assert_eq!(slots.len(), 3, "the wings and the quest tool");
        let drops = &sim.inventories[&rogue].bag.drops;
        assert_eq!(drops.len(), 10);
        assert!(
            drops
                .values()
                .all(|drop| drop.item.as_ref().unwrap().key == "katana")
        );
    }
}

#[test]
fn take_all_leaves_what_does_not_fit() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    let rogue = hero(&mut sim, "Rogue");
    load_up(&mut sim, scout, "Scout");
    let catalog = sim.catalogs.items.clone();
    let (mut bag, mut next) = inventory::copy(&mut sim, rogue).unwrap();
    for slot in 0..32 {
        let item = next.mint("katana", 1, 1, &catalog).unwrap();
        next.slots.insert(slot.to_string(), item);
    }
    inventory::commit(&mut sim, &mut bag, next, "gift", None).unwrap();
    let _ = sim.world.spawn(scout, "wetlands");
    let _ = sim.world.spawn(rogue, "wetlands");
    die(&mut sim, scout, Some(rogue));
    let before = sim.inventories[&rogue].bag.drops.len();
    let request = request(&sim, rogue);
    run(
        &mut sim,
        &mut engine(),
        vec![Event::Inventory(InventoryEvent::PickupNearby { request })],
    );
    let bag = &sim.inventories[&rogue].bag;
    assert_eq!((bag.slots.len(), bag.drops.len()), (36, before - 3));
}

#[test]
fn a_game_master_keeps_everything() {
    let mut sim = empty_sim();
    let scout = hero(&mut sim, "Scout");
    let rogue = hero(&mut sim, "Rogue");
    load_up(&mut sim, scout, "Scout");
    let account: i64 = sim
        .store
        .connect()
        .unwrap()
        .query_row(
            "SELECT account_id FROM characters WHERE id=?1",
            [scout],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(sim.store.set_role(account, "king").unwrap(), None);
    assert_eq!(sim.store.set_role(9_999, "gm").unwrap(), None);
    let name = sim.store.set_role(account, "gm").unwrap();
    assert_eq!(name.as_deref(), Some("Scout"));
    let rev = sim.inventories[&scout].bag.rev;
    die(&mut sim, scout, Some(rogue));
    assert_eq!(sim.inventories[&scout].bag.rev, rev);
    assert!(sim.inventories[&rogue].bag.drops.is_empty());

    sim.store.set_role(account, "player").unwrap();
    die(&mut sim, scout, Some(rogue));
    assert_naked(&sim, scout);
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
    drop_only(&mut sim, "bear_cub", |table| table.items.truncate(1));
    for species in ["rimefang", "bear_cub"] {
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
    crate::game::services::resource_flow::flush(&mut sim);
    let flow = sim.store.resource_flow(0).unwrap();
    assert_eq!(flow.len(), 1);
    assert_eq!(
        (flow[0].resource.as_str(), flow[0].flow.farmed),
        ("essence", 1)
    );
}
