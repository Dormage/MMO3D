//! In-world player session state. A session survives a dropped socket when it
//! has a resume ticket, matching Java `MovementDispatcher.Session`.

use std::collections::HashSet;

use crate::game::combat::state::actor::Combatant;
use crate::game::models::movement::Location;
use crate::ids::ConnId;

pub const DEFAULT_CHANNELS: [&str; 6] = ["local", "world", "trade", "whisper", "party", "guild"];

#[derive(Debug, Clone)]
pub struct Session {
    pub conn: ConnId,
    pub account_id: i64,
    pub username: String,
    pub character_id: i64,
    pub character_name: String,
    pub region: String,
    pub home_city: String,
    pub look: i32,
    /// Retry token issued by `SESSION_TICKET`. `None` disables resume.
    pub ticket: Option<[u8; 32]>,
    /// Tick at which a disconnected session retires. Zero means connected.
    pub expires: u64,
    pub transferring: bool,
    pub channels: HashSet<String>,
    pub ack: u16,
    pub rejected: bool,
    pub initial: bool,
    /// Signature of the last durable combat frame state sent to this session.
    /// `None` forces a frame so a new or resumed session receives current state.
    pub combat_hash: Option<u64>,
    /// Resource snapshot signature last sent to this session.
    pub resource_hash: Option<u64>,
    pub nearby: Vec<i64>,
    pub quest_stamp: String,
    pub bag_rev: i64,
    pub npc_packet: Vec<u8>,
    /// The safe zones this client draws, as last sent.
    pub safe_packet: Vec<u8>,
    /// The map and layout revision of the calm monsters last sent.
    pub calm: (String, String),
    /// Version of the teleport layout the client has.
    pub teleports: u64,
    /// Version of the music layout the client has.
    pub music: u64,
    /// Monster roster revision last sent. `None` until the client asks.
    pub tier_revision: Option<u64>,
    /// Item rules revision last sent. `None` until the client asks.
    pub rules_revision: Option<u64>,
    /// Tick before which auction history requests are ignored.
    pub next_history: u64,
    /// Arena match currently occupying this session. The region is the match
    /// key while this is set.
    pub match_id: Option<i64>,
    /// Timed survival run currently occupying this session.
    pub survival_id: Option<i64>,
    pub viewing: bool,
    /// The client understands the arena queue messages.
    pub arena_queue: bool,
    /// The client also understands team sizes.
    pub arena_teams: bool,
    /// The client understands guild messages.
    pub guilds: bool,
    pub guild: Option<crate::game::services::guild::Badge>,
    /// The guild bank is open on the screen.
    pub guild_bank: bool,
    /// Home location saved before entering the arena court.
    pub home: Option<Location>,
    pub home_region: Option<String>,
    /// Permanent combat actor saved while the arena temporary actor is live.
    pub arena_original: Option<Box<Combatant>>,
    /// Last location written by the periodic checkpoint.
    pub saved: Option<crate::storage::store::Location>,
    /// Last combat JSON read from the database. `None` makes the first
    /// checkpoint write the current combat state.
    pub saved_combat: Option<String>,
}

impl Session {
    pub fn new(
        conn: ConnId,
        account_id: i64,
        username: String,
        character_id: i64,
        character_name: String,
        region: String,
        look: i32,
    ) -> Self {
        Self {
            conn,
            account_id,
            username,
            character_id,
            character_name,
            region,
            home_city: "town".into(),
            look,
            ticket: None,
            expires: 0,
            transferring: false,
            channels: DEFAULT_CHANNELS
                .iter()
                .map(|channel| (*channel).to_string())
                .collect(),
            ack: 0,
            rejected: false,
            initial: true,
            combat_hash: None,
            resource_hash: None,
            nearby: Vec::new(),
            quest_stamp: String::new(),
            bag_rev: -1,
            npc_packet: Vec::new(),
            safe_packet: Vec::new(),
            calm: Default::default(),
            teleports: 0,
            music: 0,
            tier_revision: None,
            rules_revision: None,
            next_history: 0,
            match_id: None,
            survival_id: None,
            viewing: false,
            arena_queue: false,
            arena_teams: false,
            guilds: false,
            guild: None,
            guild_bank: false,
            home: None,
            home_region: None,
            arena_original: None,
            saved: None,
            saved_combat: None,
        }
    }

    /// True while either arena kind keeps the player out of the world.
    pub fn in_arena(&self) -> bool {
        self.match_id.is_some() || self.survival_id.is_some()
    }

    pub fn connected(&self) -> bool {
        self.expires == 0
    }

    pub fn accepts(&self, ticket: &[u8]) -> bool {
        let Some(candidate) = self.ticket.as_ref() else {
            return false;
        };
        if candidate.len() != ticket.len() {
            return false;
        }
        let mut difference = 0u8;
        for (left, right) in candidate.iter().zip(ticket) {
            difference |= left ^ right;
        }
        difference == 0
    }
}
