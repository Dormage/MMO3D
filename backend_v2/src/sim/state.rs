//! Simulation state owned by the loop thread.

use std::collections::{HashMap, HashSet};
use std::sync::Arc;

use crate::config::Config;
use crate::content::Catalogs;
use crate::game::combat::state::world::CombatWorld;
use crate::game::models::inventory::Inventory;
use crate::game::models::session::Session;
use crate::game::services::population::MonsterPopulation;
use crate::game::services::world::World;
use crate::ids::ConnId;
use crate::protocol::NetEncodable;
use crate::protocol::messages::{EncodedMessage, EncodedPayload};
use crate::protocol::net::ConnectionRegistry;
use crate::sim::SimHandle;
use crate::sim::status::LiveStatus;
use crate::storage::Store;
use crate::storage::market::BlackMarket;

/// Stateful services shared with the simulation thread. Handlers reach them
/// through `Sim`; no other runtime code should call them.
pub struct SimServices {
    pub store: Arc<Store>,
    pub market: Arc<BlackMarket>,
}

pub struct Sim {
    pub config: Arc<Config>,
    pub registry: Arc<ConnectionRegistry>,
    pub live: Arc<LiveStatus>,
    pub store: Arc<Store>,
    /// Player-crafted item market. All sales settle beside the bag revision.
    pub market: Arc<BlackMarket>,
    /// Movement, players, maps, and NPC layouts owned by this thread.
    pub world: World,
    /// In-world heroes keyed by character id.
    pub heroes: indexmap::IndexMap<i64, crate::game::models::combat::Hero>,
    /// Regional combat state (monsters, animation events, step clock).
    pub battles: crate::game::services::battle::Battles,
    /// Event-driven combat actors and encounters.
    pub combat: CombatWorld,
    /// Ranked arena offers and live matches.
    pub arena: crate::game::services::arena::Arena,
    /// Timed PvE survival runs.
    pub survival: crate::game::services::survival::Survival,
    /// Spawn slots, home points, and respawn timers for static monster groups.
    pub monsters: MonsterPopulation,
    /// Resource node lifecycles and respawn timers.
    pub gathering: crate::game::services::gathering::GatheringWorld,
    pub resource_flow: crate::game::services::resource_flow::ResourceFlow,
    /// Static content shared with the dashboard.
    pub catalogs: Arc<Catalogs>,
    /// Channel back to this same loop for callbacks from worker threads.
    pub events: SimHandle,
    /// Zero-based tick count, matching Java `GameLoop.getTickCount()`.
    pub tick: u64,
    /// Wall-clock time sampled once at the start of the current tick.
    pub now_ms: i64,
    pub connections: HashMap<ConnId, ConnectionInfo>,
    /// Login requests whose password hash is running off the simulation thread.
    pub pending_logins: HashSet<ConnId>,
    /// In-world sessions by current connection. A disconnected resumable
    /// session keeps the old key until the retention deadline retires it.
    pub sessions: indexmap::IndexMap<ConnId, Session>,
    /// Live bags for characters that have entered the world.
    pub inventories: HashMap<i64, Inventory>,
    /// Quest progress and the client-visible stamp for entered characters.
    pub quests: HashMap<i64, crate::game::services::quest::QuestLog>,
    /// Opened treasure chests keyed by actor id.
    pub chests: HashMap<i64, crate::game::models::chest::Chest>,
    /// Party, invitation, and trade state for online characters.
    pub social: crate::game::services::social::Social,
    /// Per-region combat presentation events waiting for the next frame.
    pub frame_events: HashMap<String, Vec<crate::game::models::combat::CombatEvent>>,
    /// Connections whose frame must flush on the next five-tick snapshot even
    /// when no presentation event is queued.
    pub combat_replies: HashSet<ConnId>,
    /// Last tick a connection was refused entry, for the lobby throttle.
    pub denied_entry: HashMap<ConnId, u64>,
    /// Failed or pending position writes, kept for the next checkpoint.
    pub dirty_locations: HashMap<i64, crate::storage::store::Location>,
    /// Failed or pending combat writes, kept for the next checkpoint.
    pub dirty_combat: HashMap<i64, String>,
    /// Key that lets a local bot sign in without a password. `None` refuses
    /// every bot.
    pub bot_key: Option<String>,
    /// When each character last finished a piece at the crafting bench.
    pub crafted_at: HashMap<i64, i64>,
    /// Which songs play on which map.
    pub music: crate::game::models::music::Music,
    /// The oldest client version that still works with this server, from
    /// `data/client_version.json`. Zero admits clients that do not say.
    pub oldest_client: i32,
}

/// Logical connection state. In-world sessions arrive with the session port.
#[derive(Debug, Clone)]
pub struct ConnectionInfo {
    pub account_id: i64,
    pub username: String,
    pub character_name: String,
    pub state: ConnectionState,
    /// The peer runs on the server's own machine. Bots must.
    pub local: bool,
    /// The client's version, or zero when it did not say.
    pub build: i32,
}

impl Default for ConnectionInfo {
    fn default() -> Self {
        Self {
            account_id: 0,
            username: String::new(),
            character_name: String::new(),
            state: ConnectionState::Connected,
            local: false,
            build: 0,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum ConnectionState {
    #[default]
    Connected,
    Authenticated,
    InWorld,
}

impl Sim {
    pub fn new(
        config: Arc<Config>,
        registry: Arc<ConnectionRegistry>,
        live: Arc<LiveStatus>,
        world: World,
        catalogs: Arc<Catalogs>,
        events: SimHandle,
        services: SimServices,
    ) -> Self {
        let monsters = MonsterPopulation::new(&world, &catalogs.monsters);
        let oldest_client = std::fs::read_to_string(config.root.join("data/client_version.json"))
            .ok()
            .and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok())
            .and_then(|version| version["oldest"].as_i64())
            .unwrap_or(0) as i32;
        Self {
            config,
            registry,
            live,
            store: services.store,
            market: services.market,
            world,
            heroes: indexmap::IndexMap::new(),
            battles: crate::game::services::battle::Battles::new(),
            combat: CombatWorld::new(),
            arena: crate::game::services::arena::Arena::default(),
            survival: crate::game::services::survival::Survival::default(),
            monsters,
            gathering: crate::game::services::gathering::GatheringWorld::default(),
            resource_flow: Default::default(),
            catalogs,
            events,
            tick: 0,
            now_ms: 0,
            connections: HashMap::new(),
            pending_logins: HashSet::new(),
            oldest_client,
            sessions: indexmap::IndexMap::new(),
            inventories: HashMap::new(),
            quests: HashMap::new(),
            chests: HashMap::new(),
            social: crate::game::services::social::Social::default(),
            frame_events: HashMap::new(),
            combat_replies: HashSet::new(),
            denied_entry: HashMap::new(),
            dirty_locations: HashMap::new(),
            dirty_combat: HashMap::new(),
            bot_key: None,
            crafted_at: HashMap::new(),
            music: Default::default(),
        }
    }

    /// Encode a message and queue it for a connection. Returns false when the
    /// connection is closed or the message cannot be encoded.
    pub fn send<M: NetEncodable>(&self, conn: ConnId, sequence: u16, message: &M) -> bool {
        let message_type = message.message_type();
        match message.encode(sequence) {
            Ok(bytes) => self.send_encoded(
                conn,
                EncodedMessage {
                    message_type,
                    bytes,
                },
            ),
            Err(error) => {
                eprintln!(
                    "[sim] tick {}: encoding {message_type:?} for connection {}: {error}",
                    self.tick, conn.0
                );
                false
            }
        }
    }

    /// Frame an already serialized payload for one connection. Use this when
    /// several connections receive the same message with different sequences.
    pub fn send_payload(&self, conn: ConnId, sequence: u16, payload: &EncodedPayload) -> bool {
        match payload.encode(sequence) {
            Ok(message) => self.send_encoded(conn, message),
            Err(error) => {
                eprintln!(
                    "[sim] tick {}: framing {:?} for connection {}: {error}",
                    self.tick, payload.message_type, conn.0
                );
                false
            }
        }
    }

    /// Queue a message that was already encoded, used when one value produces
    /// several packets or when a payload is shared by several connections.
    pub fn send_encoded(&self, conn: ConnId, message: EncodedMessage) -> bool {
        let message_type = message.message_type;
        let sent = self.registry.send(conn, message);
        if !sent {
            eprintln!(
                "[sim] tick {}: dropped {message_type:?} for closed connection {}",
                self.tick, conn.0
            );
        }
        sent
    }

    pub fn disconnect(&self, conn: ConnId) {
        self.registry.disconnect(conn);
    }

    /// Session for a character id, connected or waiting for a resume.
    pub fn session_for_character(&self, id: i64) -> Option<&Session> {
        self.sessions
            .values()
            .find(|session| session.character_id == id)
    }

    pub fn session_for_character_mut(&mut self, id: i64) -> Option<&mut Session> {
        self.sessions
            .values_mut()
            .find(|session| session.character_id == id)
    }

    /// Called once on the simulation thread after the loop exits.
    pub fn shutdown(&mut self) {
        let ids: Vec<i64> = self
            .sessions
            .values()
            .map(|session| session.character_id)
            .collect();
        crate::game::services::session::save_positions(self, ids);
        crate::game::services::resource_flow::flush(self);
    }
}
