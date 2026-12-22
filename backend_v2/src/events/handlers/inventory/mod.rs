//! Routes each inventory event to one handler file.

use anyhow::Result;

use crate::events::{Event, InventoryEvent};
use crate::sim::state::Sim;

mod admin_adjust_gold;
mod admin_give;
mod bank_gold;
mod bank_item;
mod buy;
mod changed;
pub(crate) mod common;
mod craft;
mod crafted;
mod drop;
mod equip;
mod equipment_changed;
mod expire;
pub(crate) mod gather;
mod gathered;
mod invalid_request;
mod market_quotes;
mod mill_wood;
mod monster_loot;
mod move_item;
mod pickup;
mod pickup_nearby;
mod refine;
mod refine_essence;
mod sell;
mod smelt_ore;
mod split;
mod unequip;
mod unknown_action;

pub fn handle(sim: &mut Sim, event: InventoryEvent) -> Result<Vec<Event>> {
    match event {
        InventoryEvent::Pickup { request, drop_id } => pickup::handle(sim, request, drop_id),
        InventoryEvent::PickupNearby { request } => pickup_nearby::handle(sim, request),
        InventoryEvent::BankItem {
            request,
            bank,
            src,
            dest,
            uid,
            from,
            to,
        } => bank_item::handle(sim, request, bank, src, dest, uid, from, to),
        InventoryEvent::BankGold {
            request,
            bank,
            deposit,
            amount,
        } => bank_gold::handle(sim, request, bank, deposit, amount),
        InventoryEvent::MillWood { request, station } => mill_wood::handle(sim, request, station),
        InventoryEvent::SmeltOre { request, station } => smelt_ore::handle(sim, request, station),
        InventoryEvent::RefineEssence { request, station } => {
            refine_essence::handle(sim, request, station)
        }
        InventoryEvent::Buy {
            request,
            station,
            shop,
            offer,
            dest,
        } => buy::handle(sim, request, station, shop, offer, dest),
        InventoryEvent::Sell {
            request,
            station,
            shop,
            src,
            uid,
            price,
        } => sell::handle(sim, request, station, shop, src, uid, price),
        InventoryEvent::Craft {
            request,
            station,
            offer,
            dest,
        } => craft::handle(sim, request, station, offer, dest),
        InventoryEvent::Refine {
            request,
            station,
            offer,
            dest,
        } => refine::handle(sim, request, station, offer, dest),
        InventoryEvent::Drop { request, src, uid } => drop::handle(sim, request, src, uid),
        InventoryEvent::Split {
            request,
            src,
            uid,
            amount,
        } => split::handle(sim, request, src, uid, amount),
        InventoryEvent::Move {
            request,
            src,
            dest,
            uid,
        } => move_item::handle(sim, request, src, dest, uid),
        InventoryEvent::Equip {
            request,
            src,
            dest,
            uid,
        } => equip::handle(sim, request, src, dest, uid),
        InventoryEvent::Unequip {
            request,
            src,
            dest,
            uid,
        } => unequip::handle(sim, request, src, dest, uid),
        InventoryEvent::MarketQuotes { request } => market_quotes::handle(sim, request),
        InventoryEvent::InvalidRequest { request } => invalid_request::handle(sim, request),
        InventoryEvent::UnknownAction { request, action } => {
            unknown_action::handle(sim, request, action)
        }
        InventoryEvent::Gather {
            id,
            key,
            amount,
            point,
        } => gather::handle(sim, id, key, amount, point),
        InventoryEvent::MonsterLoot {
            id,
            species,
            point,
            anchor,
        } => monster_loot::handle(sim, id, species, point, anchor),
        InventoryEvent::Expire { id } => expire::handle(sim, id),
        InventoryEvent::AdminGive {
            id,
            key,
            tier,
            count,
            reply,
        } => admin_give::handle(sim, id, key, tier, count, reply),
        InventoryEvent::AdminAdjustGold { id, amount, reply } => {
            admin_adjust_gold::handle(sim, id, amount, reply)
        }
        InventoryEvent::Changed { id } => changed::handle(sim, id),
        InventoryEvent::EquipmentChanged { id } => equipment_changed::handle(sim, id),
        InventoryEvent::Crafted { id, key, tier } => crafted::handle(sim, id, key, tier),
        InventoryEvent::Gathered { id, key, amount } => gathered::handle(sim, id, key, amount),
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;
    use std::sync::Arc;

    use super::*;
    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::events::handlers::dispatch;
    use crate::events::{Engine, InventoryRequest, Metrics, MovementEvent, TickEvent};
    use crate::game::models::position::WorldPosition;
    use crate::game::services::world::World;
    use crate::net::ConnectionRegistry;
    use crate::sim::state::SimServices;
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    fn sim() -> Sim {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("inventory.sqlite");
        let config = Arc::new(
            Config::from_args([
                "--root".to_string(),
                root.display().to_string(),
                "--db".to_string(),
                db.display().to_string(),
            ])
            .unwrap(),
        );
        let mut world = World::load_regions(&root.join("server/maps"), &["town"]).unwrap();
        world
            .enable_npcs(
                "town",
                &root.join("server/world-edits"),
                &root.join("data"),
                &root.join("server"),
            )
            .unwrap();
        let store = Arc::new(Store::open(config.db_path.clone()).unwrap());
        {
            let connection = store.connect().unwrap();
            connection
                .execute(
                    "INSERT INTO accounts(username,password) VALUES('tester','')",
                    [],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO characters(account_id,name,region,look) VALUES(1,'Tester','town',0)",
                    [],
                )
                .unwrap();
        }
        let market = Arc::new(
            BlackMarket::load(store.clone(), &root.join("data/black_market.json")).unwrap(),
        );
        let catalogs = Arc::new(Catalogs {
            combat: Arc::new(CombatCatalog::load(root.join("data")).unwrap()),
            items: Arc::new(
                ItemCatalog::load(
                    root.join("server/inventory.json"),
                    root.join("data/crafting.json"),
                    root.join("data/equipment.json"),
                )
                .unwrap(),
            ),
            monsters: Arc::new(
                MonsterCatalog::load(root.join("data"), root.join("server")).unwrap(),
            ),
            quests: Arc::new(
                QuestCatalog::load(
                    root.join("data/quests.json"),
                    root.join("assets/audio"),
                    root.join("voice_source"),
                )
                .unwrap(),
            ),
        });
        let mut sim = Sim::new(
            config,
            Arc::new(ConnectionRegistry::new()),
            Arc::new(LiveStatus::new()),
            world,
            catalogs,
            {
                let (events, input) = crate::sim::run::channel();
                std::mem::forget(input);
                events
            },
            SimServices { store, market },
        );
        sim.now_ms = 1_000_000;
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Movement(MovementEvent::Spawn {
            id: 1,
            region: "town".to_string(),
        }));
        engine.drain(0, &mut |event| dispatch(&mut sim, event));
        sim
    }

    fn request(rev: i64) -> InventoryRequest {
        InventoryRequest {
            id: 1,
            reply: None,
            combat: 0,
            rev: Some(rev),
        }
    }

    fn send(sim: &mut Sim, event: InventoryEvent) -> Vec<&'static str> {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Inventory(event));
        let mut names = Vec::new();
        engine.drain(0, &mut |event| {
            names.push(event.name());
            dispatch(sim, event)
        });
        names
    }

    fn walk_to(sim: &mut Sim, service: i32) {
        let target = sim.world.npcs("town").unwrap().service(service).unwrap();
        let map = sim.world.map("town").unwrap();
        let cell = map.nearest(target, 2100, 750);
        assert!(cell >= 0);
        let point = map.point(cell);
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Movement(MovementEvent::MoveRequested {
            id: 1,
            destination: WorldPosition::new(point.x, point.y),
            tick: sim.tick as i64,
        }));
        let mut names = Vec::new();
        engine.drain(0, &mut |event| {
            names.push(event.name());
            dispatch(sim, event)
        });
        assert!(names.contains(&"movement.move_started"));
        for _ in 0..10_000 {
            if !sim.world.snapshot(1).unwrap().moving {
                break;
            }
            let tick = sim.tick;
            let mut engine = Engine::new(Arc::new(Metrics::disabled()));
            engine.enqueue(Event::Tick(TickEvent::Tick { tick }));
            engine.drain(tick, &mut |event| dispatch(sim, event));
            sim.tick += 1;
        }
        assert!(!sim.world.snapshot(1).unwrap().moving);
        assert!(sim.world.near_service(1, service));
    }

    fn stored(sim: &mut Sim) -> crate::game::models::inventory::Bag {
        let text = sim.store.inventory(1, "{}").unwrap();
        serde_json::from_str(&text).unwrap()
    }

    #[test]
    fn move_commits_revision_and_rejects_a_stale_one() {
        let mut sim = sim();
        let starter = common::load(&mut sim, 1).unwrap();
        let uid = starter.bag.slots["0"].uid;
        let names = send(
            &mut sim,
            InventoryEvent::Move {
                request: request(0),
                src: "0".to_string(),
                dest: "20".to_string(),
                uid,
            },
        );
        assert!(names.contains(&"inventory.changed"));
        assert!(!sim.inventories[&1].bag.slots.contains_key("0"));
        assert_eq!(sim.inventories[&1].bag.slots["20"].uid, uid);
        assert_eq!(sim.inventories[&1].revision(), 1);
        assert_eq!(stored(&mut sim).rev, 1);

        let names = send(
            &mut sim,
            InventoryEvent::Move {
                request: request(0),
                src: "20".to_string(),
                dest: "0".to_string(),
                uid,
            },
        );
        assert!(!names.contains(&"inventory.changed"));
        assert_eq!(sim.inventories[&1].revision(), 1);
        assert_eq!(stored(&mut sim).rev, 1);
    }

    #[test]
    fn gather_creates_a_drop_and_pickup_nearby_collects_it() {
        let mut sim = sim();
        let point = sim.world.snapshot(1).unwrap().position;
        let names = send(
            &mut sim,
            InventoryEvent::Gather {
                id: 1,
                key: "wood_log".to_string(),
                amount: 3,
                point,
            },
        );
        assert!(names.contains(&"inventory.gathered"));
        assert_eq!(sim.inventories[&1].bag.drops.len(), 1);
        assert_eq!(sim.inventories[&1].revision(), 1);

        let names = send(
            &mut sim,
            InventoryEvent::PickupNearby {
                request: request(1),
            },
        );
        assert!(names.contains(&"inventory.changed"));
        let bag = &sim.inventories[&1].bag;
        assert!(bag.drops.is_empty());
        assert_eq!(
            bag.slots
                .values()
                .filter(|item| item.key == "wood_log")
                .map(|item| item.count)
                .sum::<i32>(),
            3
        );
        assert_eq!(stored(&mut sim).rev, 2);
    }

    #[test]
    fn admin_gold_then_bank_gold_round_trips_through_sqlite() {
        let mut sim = sim();
        walk_to(&mut sim, 103);
        common::load(&mut sim, 1).unwrap();

        send(
            &mut sim,
            InventoryEvent::AdminAdjustGold {
                id: 1,
                amount: 100,
                reply: None,
            },
        );
        assert_eq!(sim.inventories[&1].bag.gold, 100);
        assert_eq!(sim.inventories[&1].revision(), 1);

        let names = send(
            &mut sim,
            InventoryEvent::BankGold {
                request: request(1),
                bank: "BANK_CITY_1".to_string(),
                deposit: Some(true),
                amount: 40,
            },
        );
        assert!(names.contains(&"inventory.changed"));
        assert_eq!(sim.inventories[&1].bag.gold, 60);
        assert_eq!(sim.inventories[&1].bag.bank_gold, 40);
        assert_eq!(stored(&mut sim).bank_gold, 40);

        send(
            &mut sim,
            InventoryEvent::BankGold {
                request: request(2),
                bank: "BANK_CITY_1".to_string(),
                deposit: Some(false),
                amount: 40,
            },
        );
        assert_eq!(sim.inventories[&1].bag.gold, 100);
        assert_eq!(sim.inventories[&1].bag.bank_gold, 0);
        assert_eq!(stored(&mut sim).rev, 3);
    }
    #[test]
    fn equipping_refreshes_item_abilities_and_cooldowns() {
        let mut sim = sim();
        let inventory = common::load(&mut sim, 1).unwrap();
        let hero =
            crate::game::models::combat::Hero::new(1, &inventory, &sim.catalogs.items);
        sim.heroes.insert(1, hero);
        sim.tick = 10_000;
        let main_uid = sim.heroes[&1].worn["main_hand"].uid;
        let old_end = sim.tick as i64 + 5000;
        sim.heroes
            .get_mut(&1)
            .unwrap()
            .cooldowns
            .insert(main_uid, old_end);
        let snapshot = sim.world.snapshot(1).unwrap();
        let actor = crate::game::combat::state::hero::from_hero(
            &sim.heroes[&1],
            &sim.catalogs.items,
            Some(snapshot.position),
            Some(snapshot.region),
            sim.tick,
        );
        sim.combat.insert_actor(actor);
        let shield_uid = inventory.bag.slots["0"].uid;
        send(
            &mut sim,
            InventoryEvent::Equip {
                request: request(0),
                src: "0".to_string(),
                dest: "off_hand".to_string(),
                uid: shield_uid,
            },
        );
        let actor = sim.combat.actor(1).unwrap();
        assert_eq!(
            actor.item_cooldowns.get(&(main_uid as u64)),
            Some(&(old_end as u64))
        );
        assert_eq!(
            actor.item_cooldowns.get(&(shield_uid as u64)),
            Some(&(sim.tick + 500))
        );
        assert_eq!(
            actor.item_uids.get(&2).copied(),
            Some(shield_uid as u64)
        );
        assert!(
            actor
                .abilities
                .get(&2)
                .is_some_and(|key| key.starts_with("round_bash"))
        );
    }
}
