//! Routes each session event to one handler file.

use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::sim::state::Sim;

mod arena;
mod auction_history;
mod bot_login;
mod chat;
pub(crate) mod common;
mod create_character;
mod enter_world;
mod entered;
mod gather_request;
mod guild_request;
mod invalid_packet;
mod inventory_request;
mod item_rules;
mod login;
mod login_checked;
mod monster_tiers;
mod move_request;
mod quest_request;
mod register;
mod register_hashed;
mod resume;
pub(super) mod sign_out;
mod social_request;
mod stop;
mod terrain_click;
mod tick;
mod ticket;
pub(crate) mod travel;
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
        SessionEvent::ClientHello { conn, build } => {
            if let Some(info) = sim.connections.get_mut(&conn) {
                info.build = build;
            }
            Ok(Vec::new())
        }
        SessionEvent::BotLoginRequested {
            conn,
            sequence,
            key,
            username,
            look,
        } => bot_login::handle(sim, conn, sequence, key, username, look),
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
        SessionEvent::ItemRulesRequested { conn, sequence } => {
            item_rules::handle(sim, conn, sequence)
        }
        SessionEvent::MonsterTiersRequested { conn, sequence } => {
            monster_tiers::handle(sim, conn, sequence)
        }
        SessionEvent::ResumeRequested {
            conn,
            sequence,
            ticket,
        } => resume::handle(sim, conn, sequence, ticket),
        SessionEvent::SwitchCharacterRequested { conn, sequence } => {
            sign_out::switch_character(sim, conn, sequence)
        }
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
        SessionEvent::GuildRequested {
            conn,
            sequence,
            payload,
        } => guild_request::handle(sim, conn, sequence, &payload),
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
    use crate::events::handlers::session::bot_login;
    use crate::events::{Event, SessionEvent};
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
    use crate::protocol::MessageType;
    use crate::protocol::net::ConnectionRegistry;
    use crate::protocol::net::registry::Outbound;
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
        let world = World::load_regions(
            &root.join("backend_v2/maps"),
            &["town", "wetlands", "desert"],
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
        sim.connections.insert(
            CONN,
            ConnectionInfo {
                account_id: 1,
                username: "tester".to_string(),
                character_name: String::new(),
                state: ConnectionState::Authenticated,
                ..ConnectionInfo::default()
            },
        );
        sim
    }

    fn enter(sim: &mut Sim) {
        enter_world::handle(sim, CONN, 1, 1).unwrap();
        assert!(sim.sessions.contains_key(&CONN));
    }

    const NEXT: ConnId = ConnId(901);

    /// Run everything a request sets off, the way the queue does.
    fn settle(sim: &mut Sim, events: Vec<Event>) {
        let mut events = std::collections::VecDeque::from(events);
        while let Some(event) = events.pop_front() {
            if !matches!(event, Event::Scheduled { .. }) {
                events.extend(crate::events::handlers::dispatch(sim, event).unwrap());
            }
        }
    }

    fn suspend(sim: &mut Sim, whole_account: bool, suspended: bool) -> bool {
        let (reply, mut answer) = tokio::sync::oneshot::channel();
        let event = Event::Admin(crate::events::admin::AdminEvent::Suspend {
            character: 1,
            whole_account,
            suspended,
            reply,
        });
        settle(sim, vec![event]);
        answer.try_recv().unwrap().is_ok()
    }

    /// A new connection that signed in and asks for the character.
    fn comes_back(sim: &mut Sim) -> bool {
        sim.connections.insert(
            NEXT,
            ConnectionInfo {
                account_id: 1,
                username: "tester".to_string(),
                state: ConnectionState::Authenticated,
                ..ConnectionInfo::default()
            },
        );
        sim.denied_entry.clear();
        enter_world::handle(sim, NEXT, 1, 1).unwrap();
        sim.sessions.contains_key(&NEXT)
    }

    #[test]
    fn a_suspended_character_leaves_and_stays_out_until_it_is_lifted() {
        let mut sim = sim();
        enter(&mut sim);
        assert!(suspend(&mut sim, false, true));
        assert!(sim.sessions.is_empty());
        assert!(!suspend(&mut sim, false, true), "suspended twice");
        assert!(!comes_back(&mut sim));
        assert!(!sim.store.account_suspended(1).unwrap());
        // The account may be suspended on its own as well.
        assert!(!suspend(&mut sim, true, false));
        assert!(suspend(&mut sim, false, false));
        assert!(comes_back(&mut sim));
    }

    #[test]
    fn a_suspended_account_cannot_sign_in() {
        let mut sim = sim();
        enter(&mut sim);
        assert!(suspend(&mut sim, true, true));
        assert!(sim.sessions.is_empty());
        assert!(!comes_back(&mut sim));
        let mut sign_in = |sim: &mut Sim| {
            sim.connections.insert(NEXT, ConnectionInfo::default());
            sim.pending_logins.insert(NEXT);
            super::login_checked::handle(sim, NEXT, 1, "tester".to_string(), 1, false).unwrap();
            sim.connections[&NEXT].state == ConnectionState::Authenticated
        };
        assert!(!sign_in(&mut sim));
        assert!(suspend(&mut sim, true, false));
        assert!(sign_in(&mut sim));
        assert!(comes_back(&mut sim));
    }

    #[test]
    fn signing_in_again_takes_over_from_a_dead_connection() {
        let mut sim = sim();
        let (out, mut old) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(CONN, out);
        enter(&mut sim);
        sim.sessions.get_mut(&CONN).unwrap().ticket = Some([7; 32]);
        let info = |account_id: i64| ConnectionInfo {
            account_id,
            username: "tester".to_string(),
            state: ConnectionState::Authenticated,
            ..ConnectionInfo::default()
        };

        // Somebody else's account cannot do it.
        sim.connections.insert(ConnId(902), info(2));
        let events = enter_world::handle(&mut sim, ConnId(902), 1, 1).unwrap();
        settle(&mut sim, events);
        assert!(sim.sessions.contains_key(&CONN) && sim.sessions.len() == 1);

        sim.connections.insert(NEXT, info(1));
        let events = enter_world::handle(&mut sim, NEXT, 1, 1).unwrap();
        settle(&mut sim, events);
        assert_eq!(sim.sessions.keys().copied().collect::<Vec<_>>(), [NEXT]);
        assert!(sim.heroes.contains_key(&1) && sim.inventories.contains_key(&1));
        let mut closed = false;
        while let Ok(packet) = old.try_recv() {
            closed |= matches!(packet, Outbound::Close);
        }
        assert!(closed);

        // The late close of the old link and its ticket do not disturb the new one.
        settle(
            &mut sim,
            vec![Event::Connection(crate::events::ConnectionEvent::Closed {
                conn: CONN,
            })],
        );
        sim.connections
            .insert(ConnId(903), ConnectionInfo::default());
        super::resume::handle(&mut sim, ConnId(903), 1, vec![7; 32]).unwrap();
        assert_eq!(sim.sessions.keys().copied().collect::<Vec<_>>(), [NEXT]);
    }

    #[test]
    fn the_admin_can_disconnect_a_player_for_good() {
        let mut sim = sim();
        enter(&mut sim);
        sim.sessions.get_mut(&CONN).unwrap().ticket = Some([7; 32]);
        let mut kick = |sim: &mut Sim| {
            let (reply, mut answer) = tokio::sync::oneshot::channel();
            let events = crate::events::handlers::admin::handle(
                sim,
                crate::events::admin::AdminEvent::Disconnect {
                    character: 1,
                    reply,
                },
            )
            .unwrap();
            settle(sim, events);
            answer.try_recv().unwrap().is_ok()
        };
        assert!(kick(&mut sim));
        assert!(sim.sessions.is_empty() && !sim.heroes.contains_key(&1));
        assert!(!kick(&mut sim), "already offline");
    }

    fn roster_message(packet: &crate::protocol::Packet) -> String {
        assert_eq!(packet.message_type, MessageType::CharacterList);
        let length = u16::from_be_bytes([packet.payload[0], packet.payload[1]]) as usize;
        String::from_utf8(packet.payload[2..2 + length].to_vec()).unwrap()
    }

    #[test]
    fn roster_includes_only_carried_gold_for_supporting_clients() {
        let mut sim = sim();
        let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(CONN, out);
        sim.store
            .inventory(1, r#"{"gold":4294967297,"bank_gold":90}"#)
            .unwrap();
        sim.store
            .connect()
            .unwrap()
            .execute(
                "INSERT INTO characters(account_id,name,region,look) VALUES(1,'Second','town',0)",
                [],
            )
            .unwrap();
        let mut roster = |build| {
            sim.connections.get_mut(&CONN).unwrap().build = build;
            super::common::roster(&sim, CONN, 1, 1, "").unwrap();
            packets.try_recv().unwrap().into_packet().payload
        };
        let mut expected = roster(18);
        expected.extend_from_slice(&[0; 8]); // Both default looks.
        expected.extend_from_slice(&4_294_967_297_i64.to_be_bytes());
        expected.extend_from_slice(&0_i64.to_be_bytes()); // No inventory snapshot yet.
        assert_eq!(roster(19), expected);
    }

    fn bot_login(sim: &mut Sim, conn: ConnId, local: bool, key: &str, name: &str) -> i64 {
        sim.connections.insert(
            conn,
            ConnectionInfo {
                local,
                ..ConnectionInfo::default()
            },
        );
        let events = bot_login::handle(sim, conn, 1, key.to_string(), name.to_string(), 0).unwrap();
        match events.first() {
            Some(Event::Session(SessionEvent::LoginChecked { account_id, .. })) => *account_id,
            _ => 0,
        }
    }

    #[test]
    fn outdated_clients_are_told_before_their_password_is_checked() {
        let mut sim = sim();
        let conn = ConnId(60);
        let login = |sim: &mut Sim| {
            sim.connections.entry(conn).or_default();
            super::handle(
                sim,
                SessionEvent::LoginRequested {
                    conn,
                    sequence: 1,
                    username: "x".to_string(),
                    password: String::new(),
                },
            )
            .unwrap();
            sim.pending_logins.remove(&conn)
        };
        sim.oldest_client = 0;
        assert!(login(&mut sim), "older clients never say their version");
        sim.oldest_client = 5;
        assert!(!login(&mut sim));
        for (build, admitted) in [(4, false), (5, true), (6, true)] {
            super::handle(&mut sim, SessionEvent::ClientHello { conn, build }).unwrap();
            assert_eq!(login(&mut sim), admitted, "version {build}");
        }
    }

    #[test]
    fn bots_need_the_key_a_local_connection_and_their_own_name() {
        let mut sim = sim();
        let key = "k".repeat(32);
        assert_eq!(bot_login(&mut sim, ConnId(50), true, &key, "Alder"), 0);
        assert_eq!(bot_login(&mut sim, ConnId(51), true, "", "Alder"), 0);
        sim.bot_key = Some(key.clone());
        assert_eq!(bot_login(&mut sim, ConnId(52), true, "wrong", "Alder"), 0);
        assert_eq!(bot_login(&mut sim, ConnId(53), false, &key, "Alder"), 0);
        assert_eq!(bot_login(&mut sim, ConnId(54), true, &key, "tester"), 0);
        let account = bot_login(&mut sim, ConnId(55), true, &key, "Alder");
        assert!(account > 1);
        assert_eq!(
            bot_login(&mut sim, ConnId(56), true, &key, "Alder"),
            account
        );

        let hero = sim.store.list(account).unwrap()[0].id;
        assert_eq!(sim.store.role(hero).unwrap(), crate::storage::store::BOT);
        assert!(sim.store.set_role(account, "player").unwrap().is_none());
        let bag: serde_json::Value =
            serde_json::from_str(&sim.store.inventory(hero, "{}").unwrap()).unwrap();
        assert_eq!(bag["gold"], 100);
        assert!(bag["slots"].as_object().unwrap().is_empty());
        let ranking = serde_json::to_string(&sim.store.gold_ranking().unwrap()).unwrap();
        assert!(!ranking.contains("Alder"));
    }

    #[test]
    fn denied_entry_throttles_retries_for_25_ticks() {
        let mut sim = sim();
        let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(CONN, out);
        enter_world::handle(&mut sim, CONN, 1, 999).unwrap();
        let first = packets.try_recv().unwrap().into_packet();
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
        let third = packets.try_recv().unwrap().into_packet();
        assert_eq!(
            roster_message(&third),
            "Character unavailable or already online."
        );
        assert_eq!(sim.denied_entry.get(&CONN), Some(&25));
    }

    #[test]
    fn full_server_reports_the_java_message() {
        let mut sim = sim();
        for index in 0..enter_world::MAX_PLAYERS as i64 {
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
        let packet = packets.try_recv().unwrap().into_packet();
        assert_eq!(roster_message(&packet), "Server full. Try again shortly.");
        assert_eq!(sim.sessions.len(), enter_world::MAX_PLAYERS);
        assert_eq!(sim.denied_entry.get(&CONN), Some(&0));
    }

    #[test]
    fn a_map_is_occupied_while_a_hero_is_there_and_not_travelling() {
        use crate::game::services::battle::region_occupied;
        let mut sim = sim();
        assert!(!region_occupied(&sim, "town"));
        enter(&mut sim);
        let character = sim.sessions[&CONN].character_id;
        sim.sessions[&CONN].transferring = false;
        assert!(region_occupied(&sim, "town"));
        assert!(!region_occupied(&sim, "wetlands"));
        sim.sessions[&CONN].transferring = true;
        assert!(!region_occupied(&sim, "town"));
        sim.sessions[&CONN].transferring = false;
        sim.world.despawn(character);
        assert!(!region_occupied(&sim, "town"));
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
    fn the_teleporter_refuses_smuggled_goods() {
        use crate::game::services::inventory;
        for (cargo, role, arrives) in [
            (false, "player", true),
            (true, "player", false),
            (true, crate::storage::store::GM, true),
        ] {
            let mut sim = sim();
            enter(&mut sim);
            sim.store
                .connect()
                .unwrap()
                .execute("UPDATE accounts SET role=?1", [role])
                .unwrap();
            if cargo {
                let (mut own, mut next) = inventory::copy(&mut sim, 1).unwrap();
                let item = next.mint("green_spice", 1, 1, &sim.catalogs.items);
                next.slots.insert("30".to_string(), item.unwrap());
                inventory::commit(&mut sim, &mut own, next, "test", None).unwrap();
            }
            let gate = sim.world.portal("town").unwrap();
            sim.world.place_for_test(1, gate);
            super::travel::handle(&mut sim, CONN, 9, Some(1), Some(5)).unwrap();
            let region = sim.world.snapshot(1).unwrap().region.clone();
            assert_eq!(region == "desert", arrives, "{cargo} {role}");
        }
    }

    #[test]
    fn new_character_returns_to_the_chosen_city_after_travel_and_death() {
        for (code, city) in [(1, "town"), (5, "desert")] {
            let mut sim = sim();
            super::create_character::handle(&mut sim, CONN, 1, "NewHero".into(), code, 0, false)
                .unwrap();
            let id = sim.store.list(1).unwrap()[1].id;
            enter_world::handle(&mut sim, CONN, 2, id).unwrap();
            let start = sim.world.snapshot(id).unwrap();
            assert_eq!(start.region, city);
            assert_eq!(sim.sessions[&CONN].home_city, city);
            sign_out::handle(&mut sim, CONN).unwrap();
            // The next sign-in must use the last checkpoint, not the home city.
            sim.store
                .travel(
                    id,
                    city,
                    "wetlands",
                    crate::storage::store::Point {
                        x: 0,
                        y: 0,
                        height: 0,
                    },
                )
                .unwrap();
            sim.connections.insert(
                NEXT,
                ConnectionInfo {
                    account_id: 1,
                    username: "tester".into(),
                    state: ConnectionState::Authenticated,
                    ..ConnectionInfo::default()
                },
            );
            enter_world::handle(&mut sim, NEXT, 3, id).unwrap();
            assert_eq!(sim.sessions[&NEXT].region, "wetlands");
            let actor = sim.combat.actor_mut(id).unwrap();
            actor.hp = 0;
            actor.dead = true;
            actor.revive_at = 0;
            settle(
                &mut sim,
                vec![Event::Combat(crate::events::CombatEvent::HeroUpdateDue {
                    actor: id,
                })],
            );
            let actor = sim.combat.actor(id).unwrap();
            assert_eq!(actor.region.as_deref(), Some(city));
            assert_eq!(actor.hp, actor.max_hp());
            assert_eq!(actor.point, Some(start.position));
            assert!(sim.sessions[&NEXT].transferring);
            super::ticket::handle(&mut sim, NEXT, 3).unwrap();
            assert!(sim.sessions[&NEXT].ticket.is_none());
            assert_eq!(sim.sessions[&NEXT].ack, 0);
            super::zone_ready::handle(&mut sim, NEXT, 4, code).unwrap();
            assert!(!sim.sessions[&NEXT].transferring);
            let saved = &sim.store.list(1).unwrap()[1];
            assert_eq!(saved.region, city);
            assert_eq!(saved.home_city, city);
            assert_eq!(saved.location.as_ref().unwrap().start.x, start.position.x);
        }
    }

    #[test]
    fn resume_replays_a_home_transfer_missed_while_disconnected() {
        let mut sim = sim();
        enter(&mut sim);
        let approach = sim.world.approach("town").unwrap();
        sim.world.relocate(1, approach);
        travel::handle(&mut sim, CONN, 2, Some(1), Some(2)).unwrap();
        super::zone_ready::handle(&mut sim, CONN, 3, 2).unwrap();
        sim.sessions[&CONN].ticket = Some([7; 32]);
        sim.sessions[&CONN].expires = 1500;
        settle(
            &mut sim,
            vec![Event::Movement(crate::events::MovementEvent::Revive {
                id: 1,
            })],
        );
        sim.connections.insert(NEXT, ConnectionInfo::default());
        let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(NEXT, out);
        super::resume::handle(&mut sim, NEXT, 5, vec![7; 32]).unwrap();
        assert_eq!(sim.sessions[&NEXT].region, "town");
        assert!(sim.sessions[&NEXT].transferring);
        let zone = packets.try_recv().unwrap().into_packet();
        assert_eq!(zone.sequence, 0);
        super::zone_ready::handle(&mut sim, NEXT, 6, 1).unwrap();
        assert!(!sim.sessions[&NEXT].transferring);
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
    fn switching_retires_the_character_and_keeps_the_account() {
        let mut sim = sim();
        enter(&mut sim);
        let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(CONN, out);
        let events = sign_out::switch_character(&mut sim, CONN, 2).unwrap();
        settle(&mut sim, events);
        assert!(sim.combat.actor(1).is_none());
        assert!(!sim.sessions.contains_key(&CONN));
        assert_eq!(sim.connections[&CONN].state, ConnectionState::Authenticated);
        assert!(sim.connections[&CONN].character_name.is_empty());
        assert_eq!(
            roster_message(&packets.try_recv().unwrap().into_packet()),
            ""
        );
        enter(&mut sim);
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
