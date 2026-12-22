use anyhow::Result;
use serde_json::Value;

use crate::events::Event;
use crate::ids::ConnId;
use crate::protocol::{MessageType, Packet};
use crate::sim::state::Sim;
use crate::storage::auction::AuctionRepository;

use super::common;

struct Query {
    key: String,
    tier: i32,
    days: i32,
}

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    payload: &[u8],
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        return Ok(Vec::new());
    }
    if payload.len() > 256 {
        return Ok(Vec::new());
    }
    let tick = sim.tick;
    if sim
        .sessions
        .get(&conn)
        .is_some_and(|session| tick < session.next_history)
    {
        return Ok(Vec::new());
    }
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.next_history = tick + 10;
    }
    let text = String::from_utf8_lossy(payload);
    let Some(query) = parse_query(&text) else {
        return Ok(Vec::new());
    };
    if !sim.world.near_service(id, 104) || crate::game::services::combat::active_combat(sim, id) {
        return Ok(Vec::new());
    }
    if sim
        .catalogs
        .items
        .definition(&query.key, query.tier)
        .is_err()
    {
        return Ok(Vec::new());
    }
    if !matches!(query.days, 1 | 7 | 28) {
        return Ok(Vec::new());
    }
    let repository = AuctionRepository::new(sim.store.clone());
    let history = match repository.history(&query.key, i64::from(query.tier), i64::from(query.days))
    {
        Ok(history) => history,
        Err(error) => {
            eprintln!("[auction] history for character {id}: {error:#}");
            return Ok(Vec::new());
        }
    };
    let body = match serde_json::to_string(&history) {
        Ok(body) => body,
        Err(error) => {
            eprintln!("[auction] history serialization: {error}");
            return Ok(Vec::new());
        }
    };
    let Some(session) = sim.sessions.get(&conn) else {
        return Ok(Vec::new());
    };
    if session.expires != 0 {
        return Ok(Vec::new());
    }
    match Packet::new(session.ack, MessageType::AuctionHistory, body.into_bytes()) {
        Ok(packet) => {
            sim.send(conn, packet);
        }
        Err(error) => {
            eprintln!("[auction] history packet: {error}");
        }
    }
    Ok(Vec::new())
}

fn parse_query(text: &str) -> Option<Query> {
    let value: Value = serde_json::from_str(text).ok()?;
    let object = value.as_object()?;
    let key = crate::game::models::gson::string(object.get("key")?)??;
    Some(Query {
        key,
        tier: query_int(object.get("tier"))?,
        days: query_int(object.get("days"))?,
    })
}

/// Gson record primitives default to zero when omitted, but JSON null is an
/// error. Numeric strings and integer-valued floats follow the Gson reader.
fn query_int(value: Option<&Value>) -> Option<i32> {
    match value {
        None => Some(0),
        Some(value) => crate::game::models::gson::i32(value),
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;
    use std::sync::Arc;

    use rusqlite::params;
    use serde_json::Value;
    use tokio::sync::mpsc::UnboundedReceiver;

    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::events::handlers::dispatch;
    use crate::events::{Event, from_client_packet};
    use crate::game::combat::state::Combatant;
    use crate::game::models::nav::Point;
    use crate::game::models::position::WorldPosition;
    use crate::game::models::session::Session;
    use crate::game::services::world::{World, WorldResult};
    use crate::ids::ConnId;
    use crate::net::{ConnectionRegistry, Outbound};
    use crate::protocol::{MessageType, Packet};
    use crate::sim::state::{Sim, SimServices};
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    const CONN: ConnId = ConnId(7);

    struct Fixture {
        sim: Sim,
        packets: UnboundedReceiver<Outbound>,
        _directory: tempfile::TempDir,
    }

    fn fixture() -> Fixture {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("auction-history.sqlite");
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
                    "INSERT INTO accounts(id,username,password) VALUES(1,'tester','')",
                    [],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO characters(id,account_id,name,region,look) VALUES(1,1,'Hero','town',0)",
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
        let registry = Arc::new(ConnectionRegistry::new());
        let (out, packets) = tokio::sync::mpsc::unbounded_channel();
        registry.register(CONN, out);
        let mut sim = Sim::new(
            config,
            registry,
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
        assert_eq!(sim.world.spawn(1, "town"), WorldResult::Spawned);
        sim.sessions.insert(
            CONN,
            Session::new(
                CONN,
                1,
                "tester".to_string(),
                1,
                "Hero".to_string(),
                "town".to_string(),
                0,
            ),
        );
        let mut actor = Combatant::new_hero(1, "Hero".to_string(), Some(Point::new(0, 0, 0)));
        actor.region = Some("town".to_string());
        sim.combat.insert_actor(actor);
        Fixture {
            sim,
            packets,
            _directory: directory,
        }
    }

    fn add_fill(sim: &Sim) {
        let end = crate::clock::now_ms() / 1000 + 1;
        let connection = sim.store.connect().unwrap();
        connection
            .execute(
                "INSERT INTO auction_orders(id,owner,item_key,tier,sell,remaining,price,uid,definition)
                 VALUES(1,1,'woodcutting_axe',1,1,10,100,0,0)",
                [],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO auction_fills(maker_order,taker_order,buyer,seller,quantity,price,filled_at)
                 VALUES(1,NULL,1,1,2,100,?1)",
                params![end - 10],
            )
            .unwrap();
    }

    fn stand_at_auctioneer(sim: &mut Sim) {
        let target = sim
            .world
            .npcs("town")
            .and_then(|layout| layout.service(104))
            .or_else(|| {
                sim.world
                    .map("town")
                    .and_then(|map| map.services().get(&104).copied())
            })
            .expect("town auctioneer service");
        let map = sim.world.map("town").unwrap();
        let cell = map.nearest(target, 2100, 750);
        assert!(cell >= 0);
        let point = map.point(cell);
        assert_eq!(
            sim.world
                .move_to(1, WorldPosition::new(point.x, point.y), sim.tick as i64),
            WorldResult::Accepted
        );
        for tick in 1..20_000 {
            if !sim.world.snapshot(1).unwrap().moving {
                break;
            }
            sim.world.advance(1, tick);
        }
        assert!(!sim.world.snapshot(1).unwrap().moving);
        assert!(sim.world.near_service(1, 104));
    }

    fn send(fixture: &mut Fixture, sequence: u16, payload: &[u8]) -> Vec<Event> {
        let packet = Packet::new(
            sequence,
            MessageType::AuctionHistoryRequest,
            payload.to_vec(),
        )
        .unwrap();
        dispatch(&mut fixture.sim, from_client_packet(CONN, packet)).unwrap()
    }

    fn next_packet(fixture: &mut Fixture) -> Packet {
        match fixture
            .packets
            .try_recv()
            .expect("expected a response packet")
        {
            Outbound::Packet(packet) => packet,
            Outbound::Ping(_) => panic!("unexpected ping"),
            Outbound::Close => panic!("unexpected close"),
        }
    }

    fn query() -> &'static [u8] {
        br#"{"key":"woodcutting_axe","tier":1,"days":1}"#
    }

    #[test]
    fn missing_or_null_keys_are_rejected_like_the_gson_record() {
        assert!(super::parse_query(r#"{"tier":1,"days":1}"#).is_none());
        assert!(super::parse_query(r#"{"key":null,"tier":1,"days":1}"#).is_none());
        assert_eq!(
            super::parse_query(r#"{"key":1,"tier":"1","days":1}"#)
                .map(|query| (query.key, query.tier, query.days)),
            Some(("1".to_string(), 1, 1))
        );
    }

    #[test]
    fn returns_history_and_enforces_the_ten_tick_cooldown() {
        let mut fixture = fixture();
        stand_at_auctioneer(&mut fixture.sim);
        add_fill(&fixture.sim);

        assert!(send(&mut fixture, 7, query()).is_empty());
        let packet = next_packet(&mut fixture);
        assert_eq!(packet.sequence, 7);
        assert_eq!(packet.message_type, MessageType::AuctionHistory);
        let body: Value = serde_json::from_slice(&packet.payload).unwrap();
        assert_eq!(body["key"], "woodcutting_axe");
        assert_eq!(body["tier"], 1);
        assert_eq!(body["days"], 1);
        assert_eq!(body["step"], 3600);
        assert_eq!(body["points"][0]["index"], 23);
        assert_eq!(body["points"][0]["units"], 2);
        assert_eq!(body["points"][0]["gold"], 200);
        assert_eq!(fixture.sim.sessions[&CONN].ack, 7);
        assert_eq!(fixture.sim.sessions[&CONN].next_history, 10);

        send(&mut fixture, 8, query());
        assert!(fixture.packets.try_recv().is_err());
        assert_eq!(fixture.sim.sessions[&CONN].ack, 8);

        fixture.sim.tick = 10;
        send(&mut fixture, 9, query());
        assert_eq!(next_packet(&mut fixture).sequence, 9);
        assert_eq!(fixture.sim.sessions[&CONN].next_history, 20);
    }

    #[test]
    fn oversized_queries_do_not_start_the_cooldown() {
        let mut fixture = fixture();
        stand_at_auctioneer(&mut fixture.sim);
        add_fill(&fixture.sim);
        let oversized = vec![b' '; 257];

        send(&mut fixture, 7, &oversized);
        assert!(fixture.packets.try_recv().is_err());
        assert_eq!(fixture.sim.sessions[&CONN].ack, 7);
        assert_eq!(fixture.sim.sessions[&CONN].next_history, 0);

        send(&mut fixture, 8, query());
        assert_eq!(next_packet(&mut fixture).sequence, 8);
    }

    #[test]
    fn malformed_queries_still_start_the_cooldown() {
        let mut fixture = fixture();
        stand_at_auctioneer(&mut fixture.sim);
        add_fill(&fixture.sim);

        send(&mut fixture, 7, b"{");
        assert!(fixture.packets.try_recv().is_err());
        assert_eq!(fixture.sim.sessions[&CONN].next_history, 10);

        send(&mut fixture, 8, query());
        assert!(fixture.packets.try_recv().is_err());
        assert_eq!(fixture.sim.sessions[&CONN].ack, 8);
    }

    #[test]
    fn requires_the_auctioneer_and_an_idle_hero() {
        let mut away = fixture();
        add_fill(&away.sim);
        assert!(!away.sim.world.near_service(1, 104));
        send(&mut away, 7, query());
        assert!(away.packets.try_recv().is_err());

        let mut near = fixture();
        stand_at_auctioneer(&mut near.sim);
        add_fill(&near.sim);
        let mut actor = Combatant::new_hero(1, "Hero".to_string(), Some(Point::new(0, 0, 0)));
        actor.region = Some("town".to_string());
        actor.aggressive = true;
        actor.engaged_until = near.sim.tick + 100;
        near.sim.combat.insert_actor(actor);
        send(&mut near, 7, query());
        assert!(near.packets.try_recv().is_err());
    }
}
