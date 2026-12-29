use crate::events::macros::event_enum;
use crate::game::models::nav::Point;
use crate::game::models::position::WorldPosition;
use crate::ids::ConnId;
use crate::protocol::MessageType;

/// Where a client reply goes. The sequence becomes the packet header sequence,
/// matching Java `Session.ack`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ClientReply {
    pub conn: ConnId,
    pub sequence: u16,
}

event_enum! {
    /// Client sessions: connection admission, authentication, and in-world play.
    pub enum SessionEvent ["session"] {
        /// A lobby login request decoded off the simulation thread.
        LoginRequested = "login_requested" {
            conn: ConnId,
            sequence: u16,
            username: String,
            password: String,
        },
        /// The client names its version right after it connects. Clients from
        /// before the version check never do.
        ClientHello = "client_hello" {
            conn: ConnId,
            build: i32,
        },
        /// An admin-run bot signs in with the shared key instead of a password.
        BotLoginRequested = "bot_login_requested" {
            conn: ConnId,
            sequence: u16,
            key: String,
            username: String,
            look: i32,
        },
        /// A registration request. `creator` asks the client to make its own
        /// first hero instead of the server creating one.
        RegisterRequested = "register_requested" {
            conn: ConnId,
            sequence: u16,
            username: String,
            password: String,
            creator: bool,
        },
        /// PBKDF2 finished for a registration. The handler writes the account.
        RegisterHashed = "register_hashed" {
            conn: ConnId,
            sequence: u16,
            username: String,
            password_hash: String,
            creator: bool,
        },
        /// Off-thread password work finished. `account_id` is positive on
        /// success, zero for bad credentials, and negative for a storage error.
        LoginChecked = "login_checked" {
            conn: ConnId,
            sequence: u16,
            username: String,
            account_id: i64,
            register: bool,
        },
        CreateCharacterRequested = "create_character_requested" {
            conn: ConnId,
            sequence: u16,
            name: String,
            region: u8,
            look: i32,
            trailing: bool,
        },
        EnterWorldRequested = "enter_world_requested" {
            conn: ConnId,
            sequence: u16,
            character_id: i64,
        },
        SessionTicketRequested = "session_ticket_requested" {
            conn: ConnId,
            sequence: u16,
        },
        /// The client wants monster tiers for name colours and boss badges.
        MonsterTiersRequested = "monster_tiers_requested" {
            conn: ConnId,
            sequence: u16,
        },
        /// The client wants to know what cannot be destroyed, traded, or sold.
        ItemRulesRequested = "item_rules_requested" {
            conn: ConnId,
            sequence: u16,
        },
        ResumeRequested = "resume_requested" {
            conn: ConnId,
            sequence: u16,
            ticket: Vec<u8>,
        },
        /// A character has entered the world and its initial zone packet is sent.
        Entered = "entered" {
            conn: ConnId,
            id: i64,
            region: String,
        },
        SwitchCharacterRequested = "switch_character_requested" {
            conn: ConnId,
            sequence: u16,
        },
        SignOutRequested = "sign_out_requested" {
            conn: ConnId,
        },
        ZoneReady = "zone_ready" {
            conn: ConnId,
            sequence: u16,
            region: u8,
        },
        /// A 12-byte terrain click: horizontal x, horizontal y, height.
        TerrainClickRequested = "terrain_click_requested" {
            conn: ConnId,
            sequence: u16,
            point: Point,
        },
        /// An 8-byte world-position move request.
        MoveRequested = "move_requested" {
            conn: ConnId,
            sequence: u16,
            destination: WorldPosition,
        },
        StopRequested = "stop_requested" {
            conn: ConnId,
            sequence: u16,
        },
        /// A chat line in the Java `channel text` form.
        ChatRequested = "chat_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// A bag command or an empty refresh request.
        InventoryRequested = "inventory_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// An auction price history query in the fixed binary layout.
        AuctionHistoryRequested = "auction_history_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// A ranked arena operation. The payload is validated by the handler.
        ArenaRequested = "arena_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// The request carries the origin and destination region codes only
        /// when its payload is exactly two bytes.
        TeleportRequested = "teleport_requested" {
            conn: ConnId,
            sequence: u16,
            origin: Option<u8>,
            destination: Option<u8>,
        },
        /// Tick listener callback. `tick` is Java's one-based `onTick` value.
        /// `moving` is the movement set captured before this listener ran, so
        /// the advances are emitted after all listener work, matching Java.
        Tick = "tick" {
            tick: u64,
            moving: Vec<i64>,
        },
        /// Opening an NPC menu. The payload is the fixed binary NPC id.
        OpenNpcRequested = "open_npc_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// Accepting an offered quest. The payload is the fixed binary quest body.
        QuestAcceptRequested = "quest_accept_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// Turning in a quest. The payload is the fixed binary quest body.
        QuestCompleteRequested = "quest_complete_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// Party, inspect, or trade request. The payload is the fixed binary layout.
        SocialRequested = "social_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// Guild request. The payload is validated by the handler.
        GuildRequested = "guild_requested" {
            conn: ConnId,
            sequence: u16,
            payload: Vec<u8>,
        },
        /// Resource node selected by the client.
        GatherResourceRequested = "gather_resource_requested" {
            conn: ConnId,
            sequence: u16,
            resource: i64,
        },
        /// A frame that could not be decoded into an event for its type.
        InvalidPacket = "invalid_packet" {
            conn: ConnId,
            sequence: u16,
            message_type: MessageType,
        },
        /// Inbound frame while a message handler has not been ported yet.
        /// The handler logs the type and disconnects.
        UnhandledPacket = "unhandled_packet" {
            conn: ConnId,
            sequence: u16,
            message_type: MessageType,
            payload: Vec<u8>,
        },
    }
}
