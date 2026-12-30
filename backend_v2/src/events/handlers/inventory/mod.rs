//! Routes each inventory event to one handler file.

use anyhow::Result;

use crate::events::{Event, InventoryEvent};
use crate::sim::state::Sim;

mod admin_adjust_gold;
mod admin_edit;
mod admin_give;
mod auction;
mod bank_gold;
mod bank_item;
mod buy;
mod changed;
pub(crate) mod common;
mod craft;
mod crafted;
mod death_penalty;
mod drop;
mod equip;
mod equipment_changed;
mod expire;
pub(crate) mod gather;
mod gathered;
mod invalid_request;
pub(crate) mod market;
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
            amount,
        } => buy::handle(sim, request, station, shop, offer, dest, amount),
        InventoryEvent::Sell {
            request,
            station,
            shop,
            src,
            uid,
            price,
            amount,
        } => sell::handle(sim, request, station, shop, src, uid, price, amount),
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
        InventoryEvent::AuctionEdit {
            request,
            id,
            price,
            count,
        } => auction::edit(sim, request, id, price, count),
        InventoryEvent::AuctionCreate {
            request,
            src,
            uid,
            key,
            tier,
            sell,
            count,
            price,
        } => auction::create(sim, request, src, uid, key, tier, sell, count, price),
        InventoryEvent::AuctionCancel { request, id } => auction::cancel(sim, request, id),
        InventoryEvent::AuctionFill { request, id, count } => {
            auction::fill(sim, request, id, count)
        }
        InventoryEvent::AuctionInvalid { request } => auction::invalid(sim, request),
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
        InventoryEvent::BossRelic {
            id,
            species,
            point,
            anchor,
        } => monster_loot::relic(sim, id, species, point, anchor),
        InventoryEvent::MonsterLoot {
            id,
            species,
            point,
            anchor,
        } => monster_loot::handle(sim, id, species, point, anchor),
        InventoryEvent::DeathPenalty { id, killer } => death_penalty::handle(sim, id, killer),
        InventoryEvent::Expire { id } => expire::handle(sim, id),
        InventoryEvent::AdminGive {
            id,
            key,
            tier,
            count,
            reply,
        } => admin_give::handle(sim, id, key, tier, count, reply),
        InventoryEvent::AdminEdit { id, edit, reply } => admin_edit::handle(sim, id, edit, reply),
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
    use serde_json::Value;
    use tokio::sync::mpsc::UnboundedReceiver;

    use crate::events::handlers::dispatch;
    use crate::events::session::ClientReply;
    use crate::events::{
        Engine, InventoryRequest, Metrics, MovementEvent, SessionEvent, TickEvent,
    };
    use crate::game::models::inventory::{Command, Inventory};
    use crate::game::models::position::WorldPosition;
    use crate::game::models::session::Session;
    use crate::game::services::inventory as inventory_service;
    use crate::game::services::world::World;
    use crate::ids::ConnId;
    use crate::protocol::net::{ConnectionRegistry, Outbound};
    use crate::protocol::requests;
    use crate::protocol::{MessageType, Packet};
    use crate::sim::state::SimServices;
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::auction::AuctionRepository;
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
        let mut world = World::load_regions(&root.join("backend_v2/maps"), &["town"]).unwrap();
        world
            .enable_npcs_with_defaults(
                "town",
                &root.join("backend_v2/tests/world-edits"),
                &root.join("data"),
                &root.join("backend_v2/data"),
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
                    root.join("backend_v2/data/inventory.json"),
                    root.join("data/crafting.json"),
                    root.join("data/equipment.json"),
                )
                .unwrap(),
            ),
            monsters: Arc::new(
                MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap(),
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
        let bag = serde_json::to_string(&crate::game::models::inventory::Bag::sample(
            &sim.catalogs.items,
        ))
        .unwrap();
        sim.store.inventory(1, &bag).unwrap();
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

    fn walk(sim: &mut Sim, id: i64, service: i32) {
        let target = sim.world.npcs("town").unwrap().service(service).unwrap();
        let map = sim.world.map("town").unwrap();
        let cell = map.nearest(target, 2100, 750);
        assert!(cell >= 0);
        let point = map.point(cell);
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Movement(MovementEvent::MoveRequested {
            id,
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
            if !sim.world.snapshot(id).unwrap().moving {
                break;
            }
            let tick = sim.tick;
            let mut engine = Engine::new(Arc::new(Metrics::disabled()));
            engine.enqueue(Event::Tick(TickEvent::Tick { tick }));
            engine.drain(tick, &mut |event| dispatch(sim, event));
            sim.tick += 1;
        }
        assert!(!sim.world.snapshot(id).unwrap().moving);
        assert!(sim.world.near_service(id, service));
    }

    fn walk_to(sim: &mut Sim, service: i32) {
        walk(sim, 1, service);
    }

    const AUCTION_A: ConnId = ConnId(700);
    const AUCTION_B: ConnId = ConnId(701);

    fn auction_fixture() -> (
        Sim,
        UnboundedReceiver<Outbound>,
        UnboundedReceiver<Outbound>,
    ) {
        let mut sim = sim();
        {
            let connection = sim.store.connect().unwrap();
            connection
                .execute(
                    "INSERT INTO accounts(id,username,password) VALUES(2,'peer','')",
                    [],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO characters(id,account_id,name,region,look) VALUES(2,2,'Peer','town',0)",
                    [],
                )
                .unwrap();
        }
        sim.world.spawn(2, "town");
        walk(&mut sim, 1, 104);
        walk(&mut sim, 2, 104);
        let (a_out, a_in) = tokio::sync::mpsc::unbounded_channel();
        let (b_out, b_in) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(AUCTION_A, a_out);
        sim.registry.register(AUCTION_B, b_out);
        let mut a = Session::new(
            AUCTION_A,
            1,
            "tester".to_string(),
            1,
            "Tester".to_string(),
            "town".to_string(),
            0,
        );
        a.initial = false;
        let mut b = Session::new(
            AUCTION_B,
            2,
            "peer".to_string(),
            2,
            "Peer".to_string(),
            "town".to_string(),
            0,
        );
        b.initial = false;
        sim.sessions.insert(AUCTION_A, a);
        sim.sessions.insert(AUCTION_B, b);
        inventory_service::load(&mut sim, 1).unwrap();
        inventory_service::load(&mut sim, 2).unwrap();
        (sim, a_in, b_in)
    }

    fn wire(packet: &Packet) -> Value {
        let decode = crate::protocol::messages::test_decode::inventory_update;
        let decode_listing = crate::protocol::messages::test_decode::auction_listings;
        let decode_ground = crate::protocol::messages::test_decode::ground_update;
        match packet.message_type {
            MessageType::InventoryUpdate => decode(&packet.payload),
            MessageType::AuctionListings => decode_listing(&packet.payload),
            MessageType::GroundUpdate => decode_ground(&packet.payload),
            kind => panic!("unexpected message {kind:?}"),
        }
        .unwrap()
    }

    fn outbound(rx: &mut UnboundedReceiver<Outbound>) -> Vec<Packet> {
        let mut packets = Vec::new();
        while let Ok(outbound) = rx.try_recv() {
            if let Outbound::Message { .. } = &outbound {
                packets.push(outbound.into_packet());
            }
        }
        packets
    }

    fn auction_request(conn: ConnId, id: i64, sequence: u16, rev: i64) -> InventoryRequest {
        InventoryRequest {
            id,
            reply: Some(ClientReply { conn, sequence }),
            combat: 0,
            rev: Some(rev),
        }
    }

    fn inventory_of(sim: &Sim, id: i64) -> &Inventory {
        sim.inventories.get(&id).unwrap()
    }

    fn found_item(sim: &Sim, id: i64, key: &str) -> (String, i64, i32) {
        let inventory = inventory_of(sim, id);
        let (slot, item) = inventory
            .bag
            .slots
            .iter()
            .find(|(_, item)| item.key == key)
            .unwrap_or_else(|| panic!("missing {key}"));
        (slot.clone(), item.uid, item.count)
    }

    #[test]
    fn auction_create_and_match_publish_receipts_and_changed_bags() {
        let (mut sim, mut a_rx, mut b_rx) = auction_fixture();
        send(
            &mut sim,
            InventoryEvent::AdminGive {
                id: 1,
                key: "wood_log".to_string(),
                tier: 1,
                count: 5,
                reply: None,
            },
        );
        send(
            &mut sim,
            InventoryEvent::AdminAdjustGold {
                id: 2,
                amount: 1000,
                reply: None,
            },
        );
        let (a_slot, a_uid, _) = found_item(&sim, 1, "wood_log");
        let a_rev = inventory_of(&sim, 1).revision();
        let b_rev = inventory_of(&sim, 2).revision();
        {
            let a = sim.sessions.get_mut(&AUCTION_A).unwrap();
            a.ack = 10;
            a.bag_rev = a_rev;
        }
        {
            let b = sim.sessions.get_mut(&AUCTION_B).unwrap();
            b.ack = 20;
            b.bag_rev = b_rev;
        }
        send(
            &mut sim,
            InventoryEvent::AuctionCreate {
                request: auction_request(AUCTION_A, 1, 10, a_rev),
                src: a_slot,
                uid: a_uid,
                key: "wood_log".to_string(),
                tier: 1,
                sell: Some(true),
                count: 5,
                price: 10,
            },
        );

        let a_packets = outbound(&mut a_rx);
        assert_eq!(
            a_packets
                .iter()
                .map(|packet| packet.message_type)
                .collect::<Vec<_>>(),
            vec![
                MessageType::AuctionListings,
                MessageType::InventoryUpdate,
                MessageType::GroundUpdate,
            ]
        );
        assert!(a_packets.iter().all(|packet| packet.sequence == 10));
        let listing: serde_json::Value = wire(&a_packets[0]);
        assert_eq!(listing["reset"], false);
        assert_eq!(listing["last"], true);
        assert_eq!(listing["traded"], false);
        assert_eq!(listing["rows"][0]["sell"], true);
        assert_eq!(listing["rows"][0]["mine"], true);
        assert_eq!(listing["rows"][0]["count"], 5);
        assert_eq!(listing["rows"][0]["price"], 10);
        let receipt: serde_json::Value = wire(&a_packets[1]);
        assert_eq!(receipt["state"]["rev"], a_rev + 1);
        assert_eq!(receipt["message"], "");
        assert_eq!(receipt["receipt"]["left"], 5);
        assert_eq!(receipt["receipt"]["paid"], 0);
        assert!(
            receipt["state"]["slots"]
                .as_object()
                .unwrap()
                .values()
                .all(|item| item["key"] != "wood_log")
        );
        let b_packets = outbound(&mut b_rx);
        assert_eq!(b_packets.len(), 1);
        assert_eq!(b_packets[0].message_type, MessageType::AuctionListings);
        let peer_listing: serde_json::Value = wire(&b_packets[0]);
        assert_eq!(peer_listing["rows"][0]["mine"], false);
        assert_eq!(peer_listing["rows"][0]["sell"], true);
        assert!(peer_listing["rows"][0].get("craftedBy").is_none());
        assert_eq!(sim.sessions[&AUCTION_A].bag_rev, a_rev);
        assert_eq!(inventory_of(&sim, 1).revision(), a_rev + 1);
        let open = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap();
        assert_eq!(open.len(), 1);
        assert_eq!(open[0].count, 5);
        let order_id = open[0].id;

        {
            let b = sim.sessions.get_mut(&AUCTION_B).unwrap();
            b.ack = 20;
            b.bag_rev = b_rev;
        }
        send(
            &mut sim,
            InventoryEvent::AuctionCreate {
                request: auction_request(AUCTION_B, 2, 20, b_rev),
                src: String::new(),
                uid: 0,
                key: "wood_log".to_string(),
                tier: 1,
                sell: Some(false),
                count: 5,
                price: 10,
            },
        );

        let a_packets = outbound(&mut a_rx);
        assert_eq!(
            a_packets
                .iter()
                .map(|packet| packet.message_type)
                .collect::<Vec<_>>(),
            vec![
                MessageType::AuctionListings,
                MessageType::InventoryUpdate,
                MessageType::GroundUpdate,
            ]
        );
        let listing: serde_json::Value = wire(&a_packets[0]);
        assert_eq!(listing["traded"], true);
        assert_eq!(listing["rows"].as_array().unwrap().len(), 2);
        assert!(
            listing["rows"]
                .as_array()
                .unwrap()
                .iter()
                .all(|row| row["count"] == 0)
        );
        let snapshot: serde_json::Value = wire(&a_packets[1]);
        assert_eq!(snapshot["message"], "Your auction order traded.");
        assert_eq!(snapshot["state"]["gold"], 50);
        assert_eq!(snapshot["state"]["rev"], a_rev + 2);
        assert!(
            snapshot["state"]["slots"]
                .as_object()
                .unwrap()
                .values()
                .all(|item| item["key"] != "wood_log")
        );
        assert_eq!(sim.sessions[&AUCTION_A].bag_rev, a_rev + 2);

        let b_packets = outbound(&mut b_rx);
        assert_eq!(
            b_packets
                .iter()
                .map(|packet| packet.message_type)
                .collect::<Vec<_>>(),
            vec![
                MessageType::AuctionListings,
                MessageType::InventoryUpdate,
                MessageType::GroundUpdate,
            ]
        );
        let listing: serde_json::Value = wire(&b_packets[0]);
        assert_eq!(listing["traded"], true);
        assert_eq!(listing["reset"], false);
        assert!(
            listing["rows"]
                .as_array()
                .unwrap()
                .iter()
                .any(|row| row["id"] == 2 && row["mine"] == true)
        );
        let receipt: serde_json::Value = wire(&b_packets[1]);
        assert_eq!(receipt["state"]["rev"], b_rev + 1);
        assert_eq!(receipt["state"]["gold"], 950);
        assert_eq!(receipt["receipt"]["left"], 0);
        assert_eq!(receipt["receipt"]["paid"], 50);
        assert_eq!(
            receipt["state"]["slots"]
                .as_object()
                .unwrap()
                .values()
                .filter(|item| item["key"] == "wood_log")
                .map(|item| item["count"].as_i64().unwrap())
                .sum::<i64>(),
            5
        );
        assert_eq!(sim.sessions[&AUCTION_B].bag_rev, b_rev);
        assert!(
            AuctionRepository::new(sim.store.clone())
                .open_orders()
                .unwrap()
                .is_empty()
        );
        let _ = order_id;
    }

    #[test]
    fn auction_edit_validates_and_rolls_back_then_cancel_returns_goods() {
        let (mut sim, mut a_rx, mut b_rx) = auction_fixture();
        send(
            &mut sim,
            InventoryEvent::AdminGive {
                id: 1,
                key: "wood_log".to_string(),
                tier: 1,
                count: 5,
                reply: None,
            },
        );
        let (slot, uid, _) = found_item(&sim, 1, "wood_log");
        let mut rev = inventory_of(&sim, 1).revision();
        send(
            &mut sim,
            InventoryEvent::AuctionCreate {
                request: auction_request(AUCTION_A, 1, 10, rev),
                src: slot,
                uid,
                key: "wood_log".to_string(),
                tier: 1,
                sell: Some(true),
                count: 5,
                price: 10,
            },
        );
        let _ = outbound(&mut a_rx);
        let _ = outbound(&mut b_rx);
        let order_id = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap()[0]
            .id;
        rev = inventory_of(&sim, 1).revision();

        send(
            &mut sim,
            InventoryEvent::AuctionEdit {
                request: auction_request(AUCTION_A, 1, 11, rev),
                id: order_id,
                price: 10,
                count: 5,
            },
        );
        let packets = outbound(&mut a_rx);
        assert_eq!(
            packets
                .iter()
                .map(|packet| packet.message_type)
                .collect::<Vec<_>>(),
            vec![MessageType::InventoryUpdate, MessageType::GroundUpdate]
        );
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(snapshot["message"], "Change the price or quantity.");
        assert!(outbound(&mut b_rx).is_empty());

        send(
            &mut sim,
            InventoryEvent::AuctionEdit {
                request: auction_request(AUCTION_A, 1, 12, rev),
                id: order_id,
                price: 12,
                count: 3,
            },
        );
        let packets = outbound(&mut a_rx);
        assert_eq!(packets[0].message_type, MessageType::AuctionListings);
        let receipt: serde_json::Value = wire(&packets[1]);
        assert_eq!(receipt["state"]["rev"], rev + 1);
        assert_eq!(receipt["receipt"]["left"], 3);
        assert_eq!(
            receipt["state"]["slots"]
                .as_object()
                .unwrap()
                .values()
                .filter(|item| item["key"] == "wood_log")
                .map(|item| item["count"].as_i64().unwrap())
                .sum::<i64>(),
            2
        );
        let open = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap();
        assert_eq!(open.len(), 1);
        assert_eq!(open[0].id, order_id + 1);
        assert_eq!(open[0].count, 3);
        assert_eq!(open[0].price, 12);
        let _ = outbound(&mut b_rx);
        rev = inventory_of(&sim, 1).revision();

        send(
            &mut sim,
            InventoryEvent::AuctionEdit {
                request: auction_request(AUCTION_A, 1, 13, rev),
                id: order_id + 1,
                price: 12,
                count: 6,
            },
        );
        let packets = outbound(&mut a_rx);
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(snapshot["message"], "Missing required items.");
        assert_eq!(inventory_of(&sim, 1).revision(), rev);
        let open = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap();
        assert_eq!(open.len(), 1);
        assert_eq!(open[0].count, 3);
        let _ = outbound(&mut b_rx);

        send(
            &mut sim,
            InventoryEvent::AuctionCancel {
                request: auction_request(AUCTION_A, 1, 14, rev),
                id: order_id + 1,
            },
        );
        let packets = outbound(&mut a_rx);
        assert_eq!(packets[0].message_type, MessageType::AuctionListings);
        assert_eq!(packets[1].message_type, MessageType::InventoryUpdate);
        let receipt: serde_json::Value = wire(&packets[1]);
        assert_eq!(receipt["receipt"]["left"], 0);
        assert_eq!(receipt["receipt"]["paid"], 0);
        assert_eq!(
            receipt["state"]["slots"]
                .as_object()
                .unwrap()
                .values()
                .filter(|item| item["key"] == "wood_log")
                .map(|item| item["count"].as_i64().unwrap())
                .sum::<i64>(),
            5
        );
        assert!(
            AuctionRepository::new(sim.store.clone())
                .open_orders()
                .unwrap()
                .is_empty()
        );
        let _ = outbound(&mut b_rx);
    }

    #[test]
    fn unknown_inventory_action_reports_combat_before_the_operation_error() {
        let (mut sim, mut a_rx, _) = auction_fixture();
        let rev = inventory_of(&sim, 1).revision();
        send(
            &mut sim,
            InventoryEvent::UnknownAction {
                request: InventoryRequest {
                    combat: 2,
                    ..auction_request(AUCTION_A, 1, 16, rev)
                },
                action: "bogus".to_string(),
            },
        );
        let packets = outbound(&mut a_rx);
        assert_eq!(packets[0].message_type, MessageType::InventoryUpdate);
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(
            snapshot["message"],
            "Finish active combat before using equipment or services."
        );
    }

    #[test]
    fn craft_checks_the_station_before_the_offer() {
        let (mut sim, mut a_rx, _) = auction_fixture();
        assert!(!sim.world.near_service(1, 102));
        let rev = inventory_of(&sim, 1).revision();
        send(
            &mut sim,
            InventoryEvent::Craft {
                request: auction_request(AUCTION_A, 1, 17, rev),
                station: 102,
                offer: "missing_offer".to_string(),
                dest: String::new(),
            },
        );
        let packets = outbound(&mut a_rx);
        assert_eq!(packets[0].message_type, MessageType::InventoryUpdate);
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(snapshot["message"], "Visit the correct station.");
    }

    #[test]
    fn auction_save_failure_reports_a_storage_error_and_rolls_back() {
        let (mut sim, mut a_rx, mut b_rx) = auction_fixture();
        let items = sim.catalogs.items.clone();
        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
        let mut item = next.mint("arming_sword", 1, 1, &items).unwrap();
        let uuid = crate::ids::uuid_v4();
        item.instance_id = Some(uuid.clone());
        item.crafted_by = Some("Tester".to_string());
        let slot =
            crate::game::models::inventory::free(&next.slots, crate::content::items::BAG).unwrap();
        next.slots.insert(slot.clone(), item.clone());
        inventory_service::commit(&mut sim, &mut inventory, next, "craft", None).unwrap();
        let a_rev = inventory_of(&sim, 1).revision();
        send(
            &mut sim,
            InventoryEvent::AuctionCreate {
                request: auction_request(AUCTION_A, 1, 18, a_rev),
                src: slot,
                uid: item.uid,
                key: "arming_sword".to_string(),
                tier: 1,
                sell: Some(true),
                count: 1,
                price: 10,
            },
        );
        let _ = outbound(&mut a_rx);
        let _ = outbound(&mut b_rx);
        let order_id = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap()[0]
            .id;

        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 2).unwrap();
        next.gold = 100;
        inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        {
            let connection = sim.store.connect().unwrap();
            connection
                .execute(
                    "UPDATE item_instances SET item_key='katana' WHERE id=?1",
                    [&uuid],
                )
                .unwrap();
        }
        let b_rev = inventory_of(&sim, 2).revision();
        send(
            &mut sim,
            InventoryEvent::AuctionFill {
                request: auction_request(AUCTION_B, 2, 19, b_rev),
                id: order_id,
                count: 1,
            },
        );
        let packets = outbound(&mut b_rx);
        assert_eq!(packets[0].message_type, MessageType::InventoryUpdate);
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(snapshot["message"], "Inventory save failed.");
        assert_eq!(inventory_of(&sim, 2).bag.gold, 100);
        assert_eq!(sim.sessions[&AUCTION_B].bag_rev, b_rev);
        let open = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap();
        assert_eq!(open.len(), 1);
        assert_eq!(open[0].count, 1);
        let _ = outbound(&mut a_rx);
    }

    #[test]
    fn unknown_auction_command_reports_the_auction_error() {
        let (mut sim, mut a_rx, _) = auction_fixture();
        let rev = inventory_of(&sim, 1).revision();
        send(
            &mut sim,
            InventoryEvent::AuctionInvalid {
                request: auction_request(AUCTION_A, 1, 15, rev),
            },
        );
        let packets = outbound(&mut a_rx);
        assert_eq!(
            packets
                .iter()
                .map(|packet| packet.message_type)
                .collect::<Vec<_>>(),
            vec![MessageType::InventoryUpdate, MessageType::GroundUpdate]
        );
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(snapshot["message"], "Invalid auction command.");
    }

    #[test]
    fn a_full_buyer_bag_skips_the_match_without_saving_that_bag() {
        let (mut sim, mut a_rx, mut b_rx) = auction_fixture();
        {
            let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
            for index in 0..crate::content::items::BAG {
                let item = next.mint("wood_log", 1, 99, &sim.catalogs.items).unwrap();
                next.slots.insert(index.to_string(), item);
            }
            next.gold = 1000;
            inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        }
        send(
            &mut sim,
            InventoryEvent::AdminGive {
                id: 2,
                key: "wood_log".to_string(),
                tier: 1,
                count: 5,
                reply: None,
            },
        );
        let a_rev = inventory_of(&sim, 1).revision();
        send(
            &mut sim,
            InventoryEvent::AuctionCreate {
                request: auction_request(AUCTION_A, 1, 10, a_rev),
                src: String::new(),
                uid: 0,
                key: "wood_log".to_string(),
                tier: 1,
                sell: Some(false),
                count: 5,
                price: 10,
            },
        );
        let _ = outbound(&mut a_rx);
        let _ = outbound(&mut b_rx);
        let a_rev = inventory_of(&sim, 1).revision();
        let (slot, uid, _) = found_item(&sim, 2, "wood_log");
        let b_rev = inventory_of(&sim, 2).revision();
        send(
            &mut sim,
            InventoryEvent::AuctionCreate {
                request: auction_request(AUCTION_B, 2, 20, b_rev),
                src: slot,
                uid,
                key: "wood_log".to_string(),
                tier: 1,
                sell: Some(true),
                count: 5,
                price: 10,
            },
        );
        let a_packets = outbound(&mut a_rx);
        assert_eq!(
            a_packets
                .iter()
                .map(|packet| packet.message_type)
                .collect::<Vec<_>>(),
            vec![MessageType::AuctionListings]
        );
        let listing: serde_json::Value = wire(&a_packets[0]);
        assert_eq!(listing["traded"], false);
        assert_eq!(listing["rows"].as_array().unwrap().len(), 1);
        assert_eq!(listing["rows"][0]["sell"], true);
        assert_eq!(inventory_of(&sim, 1).revision(), a_rev);
        let open = AuctionRepository::new(sim.store.clone())
            .open_orders()
            .unwrap();
        assert_eq!(open.len(), 2);
        assert_eq!(open[0].owner, 1);
        assert_eq!(open[0].count, 5);
        assert_eq!(open[1].owner, 2);
        assert_eq!(open[1].count, 5);
        let connection = sim.store.connect().unwrap();
        let fills: i64 = connection
            .query_row("SELECT count(*) FROM auction_fills", [], |row| row.get(0))
            .unwrap();
        assert_eq!(fills, 0);
        let _ = outbound(&mut b_rx);
    }

    #[test]
    fn auctions_follow_the_item_rules() {
        use crate::content::items::ItemRules;
        let (mut sim, mut rx, _peer) = auction_fixture();
        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
        next.gold = 10;
        inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        let mut bid = |sim: &mut Sim, key: &str, tier| {
            let rev = inventory_of(sim, 1).revision();
            send(
                sim,
                InventoryEvent::AuctionCreate {
                    request: auction_request(AUCTION_A, 1, 10, rev),
                    src: String::new(),
                    uid: 0,
                    key: key.to_string(),
                    tier,
                    sell: Some(false),
                    count: 1,
                    price: 1,
                },
            );
            let _ = outbound(&mut rx);
            AuctionRepository::new(sim.store.clone())
                .open_orders()
                .unwrap()
                .len()
        };
        assert_eq!(bid(&mut sim, "venom_extractor", 1), 0);
        assert_eq!(bid(&mut sim, "relic_kharoz", 6), 0);
        let free = ItemRules::default();
        sim.catalogs.items.set_test_rules("relic_kharoz", free);
        assert_eq!(bid(&mut sim, "relic_kharoz", 6), 1);
        for (no_trade, no_sell) in [(true, false), (false, true)] {
            let rules = ItemRules {
                no_trade,
                no_sell,
                ..ItemRules::default()
            };
            sim.catalogs.items.set_test_rules("relic_kharoz", rules);
            assert_eq!(bid(&mut sim, "relic_kharoz", 6), 1);
        }
    }

    #[test]
    fn market_sync_sends_one_empty_reset_page_and_respects_expiry() {
        let (mut sim, mut a_rx, _) = auction_fixture();
        sim.sessions.get_mut(&AUCTION_A).unwrap().ack = 33;
        crate::events::handlers::inventory::market::sync_market(&sim, 1, AUCTION_A, 33);
        let packets = outbound(&mut a_rx);
        assert_eq!(packets.len(), 1);
        assert_eq!(packets[0].message_type, MessageType::AuctionListings);
        assert_eq!(packets[0].sequence, 33);
        let page: serde_json::Value = wire(&packets[0]);
        assert_eq!(page["reset"], true);
        assert_eq!(page["last"], true);
        assert_eq!(page["traded"], false);
        assert!(page["rows"].as_array().unwrap().is_empty());

        sim.sessions.get_mut(&AUCTION_A).unwrap().expires = 5;
        crate::events::handlers::inventory::market::sync_market(&sim, 1, AUCTION_A, 34);
        assert!(outbound(&mut a_rx).is_empty());
    }

    fn stored(sim: &mut Sim) -> crate::game::models::inventory::Bag {
        let text = sim.store.inventory(1, "{}").unwrap();
        serde_json::from_str(&text).unwrap()
    }

    #[test]
    fn boss_trophies_are_unique_statless_back_pieces() {
        let mut sim = sim();
        let point = crate::game::models::nav::Point::new(0, 0, 0);
        for species in crate::game::services::population::BOSSES {
            for _ in 0..2 {
                send(
                    &mut sim,
                    InventoryEvent::BossRelic {
                        id: 1,
                        species: species.into(),
                        point,
                        anchor: point,
                    },
                );
            }
            let key = format!("relic_{species}");
            let bag = stored(&mut sim);
            assert_eq!(bag.slots.values().filter(|item| item.key == key).count(), 1);
            assert_eq!(sim.catalogs.items.slot_for_key(&key).unwrap(), "back");
            assert!(
                sim.catalogs
                    .items
                    .gear_tier(&key, 6)
                    .unwrap()
                    .stats
                    .is_empty()
            );
        }
    }

    #[test]
    fn boss_trophy_survives_death_and_full_bag_uses_personal_bank() {
        let mut sim = sim();
        let point = crate::game::models::nav::Point::new(0, 0, 0);
        let award = |species: &str| InventoryEvent::BossRelic {
            id: 1,
            species: species.into(),
            point,
            anchor: point,
        };
        send(&mut sim, award("black_dragon"));
        let bag = stored(&mut sim);
        let (src, item) = bag
            .slots
            .iter()
            .find(|(_, i)| i.key == "relic_black_dragon")
            .unwrap();
        send(
            &mut sim,
            InventoryEvent::Drop {
                request: request(bag.rev),
                src: src.clone(),
                uid: item.uid,
            },
        );
        assert_eq!(stored(&mut sim), bag);
        send(
            &mut sim,
            InventoryEvent::Equip {
                request: request(bag.rev),
                src: src.clone(),
                dest: String::new(),
                uid: item.uid,
            },
        );
        assert_eq!(stored(&mut sim).slots["back"], *item);
        send(
            &mut sim,
            InventoryEvent::DeathPenalty {
                id: 1,
                killer: None,
            },
        );
        assert_eq!(stored(&mut sim).slots["back"], *item);

        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
        for index in 0..crate::content::items::BAG {
            let item = next.mint("wood_log", 1, 99, &sim.catalogs.items).unwrap();
            next.slots.insert(index.to_string(), item);
        }
        inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        send(&mut sim, award("orivane"));
        assert_eq!(stored(&mut sim).vault["0"].key, "relic_orivane");

        // With no room anywhere it waits on the ground, also through a death.
        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
        for index in 1..crate::content::items::BANK {
            let item = next.mint("wood_log", 1, 99, &sim.catalogs.items).unwrap();
            next.vault.insert(index.to_string(), item);
        }
        inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        send(&mut sim, award("veyl"));
        sim.now_ms += 30 * 86_400_000;
        send(&mut sim, InventoryEvent::Expire { id: 1 });
        send(
            &mut sim,
            InventoryEvent::DeathPenalty {
                id: 1,
                killer: None,
            },
        );
        let bag = stored(&mut sim);
        assert_eq!(bag.slots.len(), 1, "only the wings");
        assert_eq!(bag.drops.len(), 1);
        assert_eq!(bag.drops[0].item.as_ref().unwrap().key, "relic_veyl");
    }

    /// Hero 1 beside Tobin, with this much gold and an otherwise empty bag.
    fn at_tobin(gold: i64) -> Sim {
        let mut sim = sim();
        let actors = sim.world.npcs("town").unwrap().packet_actors();
        let [x, height, z] = actors.iter().find(|npc| npc.id == 1500).unwrap().approach;
        let tobin = crate::game::models::nav::Point::new(x, z, height);
        sim.world.place_for_test(1, tobin);
        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
        next.slots.clear();
        next.gold = gold;
        inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        sim
    }

    fn carry(sim: &mut Sim, id: i64, key: &str, count: usize) {
        let (mut inventory, mut next) = inventory_service::copy(sim, id).unwrap();
        for _ in 0..count {
            let item = next.mint(key, 1, 1, &sim.catalogs.items).unwrap();
            let slot = crate::game::models::inventory::free(&next.slots, 35).unwrap();
            next.slots.insert(slot, item);
        }
        inventory_service::commit(sim, &mut inventory, next, "test", None).unwrap();
    }

    fn count(bag: &crate::game::models::inventory::Bag, key: &str) -> i32 {
        let slots = bag.slots.values().filter(|item| item.key == key);
        slots.map(|item| item.count).sum()
    }

    #[test]
    fn tobin_sells_spice_and_pays_for_powder() {
        let mut sim = at_tobin(100);
        let buy = |sim: &mut Sim, offer: &str, amount| {
            let rev = stored(sim).rev;
            let event = InventoryEvent::Buy {
                request: request(rev),
                station: 1500,
                shop: None,
                offer: offer.to_string(),
                dest: String::new(),
                amount,
            };
            send(sim, event);
            let bag = stored(sim);
            (bag.gold, count(&bag, "green_spice"))
        };
        assert_eq!(buy(&mut sim, "green_spice", 4), (60, 4));
        // All or nothing: too expensive, not his goods, and odd quantities.
        assert_eq!(buy(&mut sim, "green_spice", 7), (60, 4));
        assert_eq!(buy(&mut sim, "white_powder", 1), (60, 4));
        assert_eq!(buy(&mut sim, "green_spice", 0), (60, 4));
        assert_eq!(buy(&mut sim, "green_spice", -5), (60, 4));
        assert_eq!(buy(&mut sim, "green_spice", 9_999_999), (60, 4));

        carry(&mut sim, 1, "white_powder", 5);
        let sell = |sim: &mut Sim, station, key: &str, amount| {
            let bag = stored(sim);
            let (src, item) = bag.slots.iter().find(|(_, i)| i.key == key).unwrap();
            let event = InventoryEvent::Sell {
                request: request(bag.rev),
                station,
                shop: (station == 107).then(|| "starter_blacksmith".to_string()),
                src: src.clone(),
                uid: item.uid,
                price: 0,
                amount,
            };
            send(sim, event);
            let bag = stored(sim);
            (bag.gold, count(&bag, "white_powder"))
        };
        assert_eq!(sell(&mut sim, 1500, "white_powder", 6), (60, 5));
        assert_eq!(sell(&mut sim, 1500, "white_powder", 3), (120, 2));
        assert_eq!(sell(&mut sim, 1500, "green_spice", 1), (120, 2));
        // Nobody else takes it, and Tobin only trades with those beside him.
        let smith = sim.world.npcs("town").unwrap().service(107).unwrap();
        sim.world.place_for_test(1, smith);
        assert_eq!(sell(&mut sim, 107, "white_powder", 1), (120, 2));
        assert_eq!(sell(&mut sim, 1500, "white_powder", 1), (120, 2));
        assert_eq!(buy(&mut sim, "green_spice", 1), (120, 4));
    }

    #[test]
    fn smuggled_goods_stay_out_of_the_bank() {
        let mut sim = at_tobin(0);
        let banker = sim.world.npcs("town").unwrap().service(103).unwrap();
        sim.world.place_for_test(1, banker);
        carry(&mut sim, 1, "green_spice", 1);
        let (mut inventory, mut next) = inventory_service::copy(&mut sim, 1).unwrap();
        let log = next.mint("wood_log", 1, 1, &sim.catalogs.items).unwrap();
        next.vault.insert("0".to_string(), log);
        inventory_service::commit(&mut sim, &mut inventory, next, "test", None).unwrap();
        let bag = stored(&mut sim);
        let (goods, log) = (bag.slots["0"].uid, bag.vault["0"].uid);
        // Neither put in, nor swapped with something in the bank.
        for (dest, uid, from) in [("", goods, 0), ("0", goods, 0), ("0", log, 1)] {
            let event = InventoryEvent::BankItem {
                request: request(bag.rev),
                bank: "BANK_CITY_1".to_string(),
                src: "0".to_string(),
                dest: dest.to_string(),
                uid,
                from,
                to: 1 - from,
            };
            send(&mut sim, event);
            assert_eq!(stored(&mut sim), bag);
        }
    }

    #[test]
    fn without_a_killer_smuggled_goods_stay_where_the_carrier_fell() {
        let mut sim = at_tobin(0);
        carry(&mut sim, 1, "green_spice", 3);
        carry(&mut sim, 1, "ore", 1);
        let place = sim.world.snapshot(1).unwrap().position;
        let die = |sim: &mut Sim| {
            let event = InventoryEvent::DeathPenalty {
                id: 1,
                killer: None,
            };
            send(sim, event);
            stored(sim)
        };
        let bag = die(&mut sim);
        assert!(bag.slots.is_empty());
        assert_eq!(bag.drops.len(), 3, "the ore is gone");
        // Dying again somewhere else does not move them along.
        let smith = sim.world.npcs("town").unwrap().service(107).unwrap();
        sim.world.place_for_test(1, smith);
        let again = die(&mut sim);
        assert_eq!(again.drops, bag.drops);
        sim.now_ms += 50 * 60_000;
        send(&mut sim, InventoryEvent::Expire { id: 1 });
        sim.world.place_for_test(1, place);
        for _ in 0..3 {
            let rev = stored(&mut sim).rev;
            let request = request(rev);
            send(&mut sim, InventoryEvent::PickupNearby { request });
        }
        assert_eq!(count(&stored(&mut sim), "green_spice"), 3);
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
    fn stale_bag_save_reloads_and_reports_the_change() {
        let (mut sim, mut a_rx, _) = auction_fixture();
        let rev = inventory_of(&sim, 1).revision();
        let mut stored = inventory_of(&sim, 1).bag.clone();
        stored.gold = 777;
        stored.rev = rev + 1;
        let encoded = serde_json::to_string(&stored).unwrap();
        {
            let connection = sim.store.connect().unwrap();
            connection
                .execute(
                    "UPDATE character_inventory SET revision=?1, snapshot=?2 WHERE character_id=1",
                    rusqlite::params![stored.rev, encoded],
                )
                .unwrap();
        }
        let (slot, uid) = inventory_of(&sim, 1)
            .bag
            .slots
            .iter()
            .find(|(slot, _)| slot.parse::<usize>().is_ok())
            .map(|(slot, item)| (slot.clone(), item.uid))
            .unwrap();
        {
            let session = sim.sessions.get_mut(&AUCTION_A).unwrap();
            session.ack = 33;
            session.bag_rev = rev;
        }
        send(
            &mut sim,
            InventoryEvent::Drop {
                request: auction_request(AUCTION_A, 1, 33, rev),
                src: slot,
                uid,
            },
        );

        let packets = outbound(&mut a_rx);
        assert_eq!(packets[0].message_type, MessageType::InventoryUpdate);
        assert_eq!(packets[0].sequence, 33);
        let snapshot: serde_json::Value = wire(&packets[0]);
        assert_eq!(snapshot["message"], "Bag changed. Try again.");
        assert_eq!(snapshot["state"]["gold"], 777);
        assert_eq!(snapshot["state"]["rev"], rev + 1);
        assert_eq!(inventory_of(&sim, 1).bag.gold, 777);
        assert_eq!(inventory_of(&sim, 1).revision(), rev + 1);
        assert_eq!(sim.sessions[&AUCTION_A].bag_rev, rev + 1);
    }

    #[test]
    fn inventory_packets_apply_gear_changes_before_the_next_packet() {
        let mut sim = sim();
        let conn = ConnId(900);
        let (out, _input) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(conn, out);
        let mut session = Session::new(
            conn,
            1,
            "tester".to_string(),
            1,
            "Tester".to_string(),
            "town".to_string(),
            0,
        );
        session.initial = false;
        sim.sessions.insert(conn, session);
        let inventory = inventory_service::load(&mut sim, 1).unwrap();
        let hero = crate::game::models::combat::Hero::new(1, &inventory, &sim.catalogs.items);
        sim.heroes.insert(1, hero);

        let rev = inventory_of(&sim, 1).revision();
        let (slot, uid, _) = found_item(&sim, 1, "round_shield");
        let equip = requests::encode::inventory(&Command {
            action: Some("equip".to_string()),
            src: slot.clone(),
            uid,
            rev: Some(rev),
            ..Command::default()
        });
        let unequip = requests::encode::inventory(&Command {
            action: Some("unequip".to_string()),
            src: "off_hand".to_string(),
            dest: slot.clone(),
            uid,
            rev: Some(rev + 1),
            ..Command::default()
        });

        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Session(SessionEvent::InventoryRequested {
            conn,
            sequence: 1,
            payload: equip,
        }));
        engine.enqueue(Event::Session(SessionEvent::InventoryRequested {
            conn,
            sequence: 2,
            payload: unequip,
        }));
        engine.drain(0, &mut |event| dispatch(&mut sim, event));

        let inventory = inventory_of(&sim, 1);
        assert_eq!(inventory.revision(), rev + 2);
        assert_eq!(inventory.bag.slots[&slot].key, "round_shield");
        assert!(!inventory.bag.slots.contains_key("off_hand"));
    }

    #[test]
    fn equipping_refreshes_item_abilities_and_cooldowns() {
        let mut sim = sim();
        let inventory = common::load(&mut sim, 1).unwrap();
        let hero = crate::game::models::combat::Hero::new(1, &inventory, &sim.catalogs.items);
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
        assert_eq!(actor.item_uids.get(&2).copied(), Some(shield_uid as u64));
        assert!(
            actor
                .abilities
                .get(&2)
                .is_some_and(|key| key.starts_with("round_bash"))
        );
    }
}
