//! Routes each session event to one handler file.

use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::sim::state::Sim;

mod arena;
mod auction_history;
mod chat;
pub(crate) mod common;
mod create_character;
mod enter_world;
mod entered;
mod gather_request;
mod invalid_packet;
mod inventory_request;
mod login;
mod login_checked;
mod move_request;
mod quest_request;
mod register;
mod register_hashed;
mod resume;
mod sign_out;
mod social_request;
mod stop;
mod terrain_click;
mod tick;
mod ticket;
mod travel;
mod unhandled_packet;
mod zone_ready;

pub fn handle(sim: &mut Sim, event: SessionEvent) -> Result<Vec<Event>> {
    match event {
        SessionEvent::LoginRequested {
            conn,
            sequence,
            username,
            password,
        } => login::handle(sim, conn, sequence, username, password),
        SessionEvent::RegisterRequested {
            conn,
            sequence,
            username,
            password,
            creator,
        } => register::handle(sim, conn, sequence, username, password, creator),
        SessionEvent::RegisterHashed {
            conn,
            sequence,
            username,
            password_hash,
            creator,
        } => register_hashed::handle(sim, conn, sequence, username, password_hash, creator),
        SessionEvent::LoginChecked {
            conn,
            sequence,
            username,
            account_id,
            register,
        } => login_checked::handle(sim, conn, sequence, username, account_id, register),
        SessionEvent::CreateCharacterRequested {
            conn,
            sequence,
            name,
            region,
            look,
            trailing,
        } => create_character::handle(sim, conn, sequence, name, region, look, trailing),
        SessionEvent::EnterWorldRequested {
            conn,
            sequence,
            character_id,
        } => enter_world::handle(sim, conn, sequence, character_id),
        SessionEvent::SessionTicketRequested { conn, sequence } => {
            ticket::handle(sim, conn, sequence)
        }
        SessionEvent::ResumeRequested {
            conn,
            sequence,
            ticket,
        } => resume::handle(sim, conn, sequence, ticket),
        SessionEvent::SignOutRequested { conn } => sign_out::handle(sim, conn),
        SessionEvent::ZoneReady {
            conn,
            sequence,
            region,
        } => zone_ready::handle(sim, conn, sequence, region),
        SessionEvent::ChatRequested {
            conn,
            sequence,
            payload,
        } => chat::handle(sim, conn, sequence, &payload),
        SessionEvent::OpenNpcRequested {
            conn,
            sequence,
            payload,
        } => quest_request::handle(sim, conn, sequence, quest_request::Kind::Open, &payload),
        SessionEvent::QuestAcceptRequested {
            conn,
            sequence,
            payload,
        } => quest_request::handle(sim, conn, sequence, quest_request::Kind::Accept, &payload),
        SessionEvent::QuestCompleteRequested {
            conn,
            sequence,
            payload,
        } => quest_request::handle(sim, conn, sequence, quest_request::Kind::Complete, &payload),
        SessionEvent::SocialRequested {
            conn,
            sequence,
            payload,
        } => social_request::handle(sim, conn, sequence, &payload),
        SessionEvent::GatherResourceRequested {
            conn,
            sequence,
            resource,
        } => gather_request::handle(sim, conn, sequence, resource),
        SessionEvent::InventoryRequested {
            conn,
            sequence,
            payload,
        } => inventory_request::handle(sim, conn, sequence, &payload),
        SessionEvent::AuctionHistoryRequested {
            conn,
            sequence,
            payload,
        } => auction_history::handle(sim, conn, sequence, &payload),
        SessionEvent::ArenaRequested {
            conn,
            sequence,
            payload,
        } => arena::handle(sim, conn, sequence, &payload),
        SessionEvent::TerrainClickRequested {
            conn,
            sequence,
            point,
        } => terrain_click::handle(sim, conn, sequence, point),
        SessionEvent::MoveRequested {
            conn,
            sequence,
            destination,
        } => move_request::handle(sim, conn, sequence, destination),
        SessionEvent::StopRequested { conn, sequence } => stop::handle(sim, conn, sequence),
        SessionEvent::TeleportRequested {
            conn,
            sequence,
            origin,
            destination,
        } => travel::handle(sim, conn, sequence, origin, destination),
        SessionEvent::Tick { tick, moving } => tick::handle(sim, tick, moving),
        SessionEvent::Entered { conn, id, region } => entered::handle(sim, conn, id, region),
        SessionEvent::InvalidPacket {
            conn,
            sequence,
            message_type,
        } => invalid_packet::handle(sim, conn, sequence, message_type),
        SessionEvent::UnhandledPacket {
            conn,
            sequence,
            message_type,
            payload,
        } => unhandled_packet::handle(sim, conn, sequence, message_type, payload),
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;
    use std::sync::Arc;

    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::content::regions;
    use crate::game::models::session::Session;
    use crate::game::services::world::World;
    use crate::ids::ConnId;
    use crate::net::ConnectionRegistry;
    use crate::net::registry::Outbound;
    use crate::protocol::MessageType;
    use crate::sim::state::{ConnectionInfo, ConnectionState, Sim, SimServices};
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    use super::{enter_world, sign_out, travel};

    const CONN: ConnId = ConnId(900);

    fn sim() -> Sim {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("session.sqlite");
        let config = Arc::new(
            Config::from_args([
                "--root".to_string(),
                root.display().to_string(),
                "--db".to_string(),
                db.display().to_string(),
            ])
            .unwrap(),
        );
        let world = World::load_regions(&root.join("server/maps"), &["town", "wetlands"]).unwrap();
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
        sim.connections.insert(
            CONN,
            ConnectionInfo {
                account_id: 1,
                username: "tester".to_string(),
                character_name: String::new(),
                state: ConnectionState::Authenticated,
            },
        );
        sim
    }

    fn enter(sim: &mut Sim) {
        enter_world::handle(sim, CONN, 1, 1).unwrap();
        assert!(sim.sessions.contains_key(&CONN));
    }

    fn roster_message(packet: &crate::protocol::Packet) -> String {
        assert_eq!(packet.message_type, MessageType::CharacterList);
        let length = u16::from_be_bytes([packet.payload[0], packet.payload[1]]) as usize;
        String::from_utf8(packet.payload[2..2 + length].to_vec()).unwrap()
    }

    #[test]
    fn denied_entry_throttles_retries_for_25_ticks() {
        let mut sim = sim();
        let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(CONN, out);
        enter_world::handle(&mut sim, CONN, 1, 999).unwrap();
        let first = match packets.try_recv().unwrap() {
            Outbound::Packet(packet) => packet,
            other => panic!("expected roster packet, got {other:?}"),
        };
        assert_eq!(
            roster_message(&first),
            "Character unavailable or already online."
        );
        assert_eq!(sim.denied_entry.get(&CONN), Some(&0));

        sim.tick = 24;
        enter_world::handle(&mut sim, CONN, 2, 999).unwrap();
        assert!(matches!(packets.try_recv().unwrap(), Outbound::Close));
        assert_eq!(sim.denied_entry.get(&CONN), Some(&0));

        sim.tick = 25;
        enter_world::handle(&mut sim, CONN, 3, 999).unwrap();
        let third = match packets.try_recv().unwrap() {
            Outbound::Packet(packet) => packet,
            other => panic!("expected roster packet, got {other:?}"),
        };
        assert_eq!(
            roster_message(&third),
            "Character unavailable or already online."
        );
        assert_eq!(sim.denied_entry.get(&CONN), Some(&25));
    }

    #[test]
    fn full_server_reports_the_java_message() {
        let mut sim = sim();
        for index in 0..128i64 {
            sim.sessions.insert(
                ConnId(10_000 + index as u64),
                Session::new(
                    ConnId(10_000 + index as u64),
                    2,
                    "other".to_string(),
                    index + 100,
                    format!("Other{index}"),
                    "town".to_string(),
                    0,
                ),
            );
        }
        let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(CONN, out);
        enter_world::handle(&mut sim, CONN, 1, 1).unwrap();
        let packet = match packets.try_recv().unwrap() {
            Outbound::Packet(packet) => packet,
            other => panic!("expected roster packet, got {other:?}"),
        };
        assert_eq!(roster_message(&packet), "Server full. Try again shortly.");
        assert_eq!(sim.sessions.len(), 128);
        assert_eq!(sim.denied_entry.get(&CONN), Some(&0));
    }

    #[test]
    fn enter_world_creates_the_combat_actor_before_returning() {
        let mut sim = sim();
        enter(&mut sim);
        let actor = sim.combat.actor(1).expect("combat actor after enter");
        assert_eq!(actor.region.as_deref(), Some("town"));
        assert_eq!(actor.hp, actor.max_hp());
    }

    #[test]
    fn travel_moves_and_clears_the_combat_actor_before_returning() {
        let mut sim = sim();
        enter(&mut sim);
        let approach = sim.world.approach("town").unwrap();
        sim.world.relocate(1, approach);
        if let Some(actor) = sim.combat.actor_mut(1) {
            actor.opponent = Some(2);
            actor.duel_start = Some(approach);
            actor.target = Some(2);
        }

        travel::handle(
            &mut sim,
            CONN,
            2,
            Some(regions::code("town")),
            Some(regions::code("wetlands")),
        )
        .unwrap();

        let actor = sim.combat.actor(1).expect("combat actor after travel");
        assert_eq!(actor.region.as_deref(), Some("wetlands"));
        assert!(actor.opponent.is_none());
        assert!(actor.duel_start.is_none());
        assert!(actor.target.is_none());
        assert!(sim.sessions[&CONN].transferring);
    }

    #[test]
    fn expired_tick_retires_and_clears_the_combat_actor_before_social_tick() {
        let mut sim = sim();
        enter(&mut sim);
        sim.sessions.get_mut(&CONN).unwrap().expires = 1;

        let events = crate::events::handlers::tick::handle(
            &mut sim,
            crate::events::TickEvent::Tick { tick: 0 },
        )
        .unwrap();

        assert!(sim.combat.actor(1).is_none());
        assert!(!sim.sessions.contains_key(&CONN));
        assert!(events.iter().any(|event| event.name() == "social.tick"));
    }

    #[test]
    fn sign_out_removes_the_combat_actor_before_returning() {
        let mut sim = sim();
        enter(&mut sim);
        assert!(sim.combat.actor(1).is_some());

        sign_out::handle(&mut sim, CONN).unwrap();

        assert!(sim.combat.actor(1).is_none());
        assert!(!sim.sessions.contains_key(&CONN));
    }
}
