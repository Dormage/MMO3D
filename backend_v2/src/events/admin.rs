//! Dashboard write commands. The HTTP layer sends one and waits on its reply.

use std::collections::BTreeMap;

use serde_json::{Map, Value};

use crate::content::items::ItemRules;
use crate::events::macros::event_enum;
use crate::storage::market::{Pricing, TuningChange};

/// Why a dashboard write was refused. Validation failures become HTTP 400 and
/// everything else becomes HTTP 500, matching the Java admin server.
#[derive(Debug, Clone)]
pub enum AdminFailure {
    Invalid(String),
    Internal(String),
}

impl AdminFailure {
    pub fn invalid(message: impl Into<String>) -> Self {
        Self::Invalid(message.into())
    }

    pub fn internal(message: impl Into<String>) -> Self {
        Self::Internal(message.into())
    }
}

pub type AdminReply = tokio::sync::oneshot::Sender<Result<Value, AdminFailure>>;

event_enum! {
    /// Writes issued by the dashboard. Each carries a reply channel the HTTP
    /// task awaits with the same six second limit as Java `adminCall`.
    pub enum AdminEvent ["admin"] {
        CreateAccount = "create_account" {
            username: String,
            password: String,
            character_name: Option<String>,
            reply: AdminReply,
        },
        SetRole = "set_role" {
            account: i64,
            role: String,
            reply: AdminReply,
        },
        Disconnect = "disconnect" {
            character: i64,
            reply: AdminReply,
        },
        Suspend = "suspend" {
            character: i64,
            whole_account: bool,
            suspended: bool,
            reply: AdminReply,
        },
        Rename = "rename" {
            character: i64,
            name: String,
            username: String,
            reply: AdminReply,
        },
        EditGear = "edit_gear" {
            key: String,
            tier: i32,
            name: Option<String>,
            stats: Map<String, Value>,
            reply: AdminReply,
        },
        EditItemRules = "edit_item_rules" {
            key: String,
            rules: ItemRules,
            reply: AdminReply,
        },
        ConfigureMarket = "configure_market" {
            pricing: Pricing,
            reply: AdminReply,
        },
        TuneMarket = "tune_market" {
            change: TuningChange,
            reply: AdminReply,
        },
        SaveQuest = "save_quest" {
            id: String,
            quest: Option<Map<String, Value>>,
            revision: i32,
            reply: AdminReply,
        },
        MonsterGear = "monster_gear" {
            reply: AdminReply,
        },
        SaveMonster = "save_monster" {
            draft: crate::game::services::monster_gear::MonsterDraft,
            reply: AdminReply,
        },
        MonsterDrops = "monster_drops" {
            reply: AdminReply,
        },
        SaveDrops = "save_drops" {
            draft: crate::game::services::monster_gear::DropsDraft,
            reply: AdminReply,
        },
        SpawnSummary = "spawn_summary" {
            reply: AdminReply,
        },
        SpawnChange = "spawn_change" {
            change: crate::game::services::population::SpawnChange,
            reply: AdminReply,
        },
        ResourceCapacity = "resource_capacity" {
            reply: AdminReply,
        },
        WorldRegions = "world_regions" {
            reply: AdminReply,
        },
        WorldMap = "world_map" {
            region: String,
            reply: AdminReply,
        },
        WorldSave = "world_save" {
            region: String,
            draft: crate::game::services::population::MonsterLayoutDraft,
            reply: AdminReply,
        },
        WorldResources = "world_resources" {
            region: String,
            draft: crate::game::services::gathering::GatheringLayoutDraft,
            reply: AdminReply,
        },
        WorldSafe = "world_safe" {
            region: String,
            draft: crate::game::models::safe_zone::SafeDraft,
            reply: AdminReply,
        },
        WorldTeleports = "world_teleports" {
            draft: crate::game::models::teleport::TeleportDraft,
            reply: AdminReply,
        },
        Music = "music" {
            reply: AdminReply,
        },
        MusicSave = "music_save" {
            draft: crate::game::models::music::MusicDraft,
            reply: AdminReply,
        },
        WorldNpcs = "world_npcs" {
            region: String,
            draft: crate::game::models::npc::Draft,
            reply: AdminReply,
        },
    }
}

#[allow(dead_code)]
type Stats = BTreeMap<String, i64>;
