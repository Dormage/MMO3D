use crate::events::macros::event_enum;
use crate::events::session::ClientReply;
use crate::game::models::nav::Point;

/// Admin routes await this after the loop has applied the write.
pub type AdminReply = tokio::sync::oneshot::Sender<Result<(), String>>;

/// Everything a client inventory request needs before touching the bag.
#[derive(Debug, Clone, Copy)]
pub struct InventoryRequest {
    pub id: i64,
    pub reply: Option<ClientReply>,
    pub combat: u8,
    pub rev: Option<i64>,
}

event_enum! {
    /// Bag requests, service actions, internal award hooks, and resulting facts.
    pub enum InventoryEvent ["inventory"] {
        Pickup = "pickup" {
            request: InventoryRequest,
            drop_id: i64,
        },
        PickupNearby = "pickup_nearby" {
            request: InventoryRequest,
        },
        BankItem = "bank_item" {
            request: InventoryRequest,
            bank: String,
            src: String,
            dest: String,
            uid: i64,
            from: i32,
            to: i32,
        },
        BankGold = "bank_gold" {
            request: InventoryRequest,
            bank: String,
            deposit: Option<bool>,
            amount: i64,
        },
        MillWood = "mill_wood" {
            request: InventoryRequest,
            station: i32,
        },
        SmeltOre = "smelt_ore" {
            request: InventoryRequest,
            station: i32,
        },
        RefineEssence = "refine_essence" {
            request: InventoryRequest,
            station: i32,
        },
        Buy = "buy" {
            request: InventoryRequest,
            station: i32,
            shop: Option<String>,
            offer: String,
            dest: String,
            amount: i64,
        },
        Sell = "sell" {
            request: InventoryRequest,
            station: i32,
            shop: Option<String>,
            src: String,
            uid: i64,
            price: i32,
            amount: i64,
        },
        Craft = "craft" {
            request: InventoryRequest,
            station: i32,
            offer: String,
            dest: String,
        },
        Refine = "refine" {
            request: InventoryRequest,
            station: i32,
            offer: String,
            dest: String,
        },
        Drop = "drop" {
            request: InventoryRequest,
            src: String,
            uid: i64,
        },
        Split = "split" {
            request: InventoryRequest,
            src: String,
            uid: i64,
            amount: i64,
        },
        Move = "move" {
            request: InventoryRequest,
            src: String,
            dest: String,
            uid: i64,
        },
        Equip = "equip" {
            request: InventoryRequest,
            src: String,
            dest: String,
            uid: i64,
        },
        Unequip = "unequip" {
            request: InventoryRequest,
            src: String,
            dest: String,
            uid: i64,
        },
        MarketQuotes = "market_quotes" {
            request: InventoryRequest,
        },
        AuctionEdit = "auction_edit" {
            request: InventoryRequest,
            id: i64,
            price: i32,
            count: i32,
        },
        AuctionCreate = "auction_create" {
            request: InventoryRequest,
            src: String,
            uid: i64,
            key: String,
            tier: i32,
            sell: Option<bool>,
            count: i32,
            price: i32,
        },
        AuctionCancel = "auction_cancel" {
            request: InventoryRequest,
            id: i64,
        },
        AuctionFill = "auction_fill" {
            request: InventoryRequest,
            id: i64,
            count: i32,
        },
        AuctionInvalid = "auction_invalid" {
            request: InventoryRequest,
        },
        InvalidRequest = "invalid_request" {
            request: InventoryRequest,
        },
        UnknownAction = "unknown_action" {
            request: InventoryRequest,
            action: String,
        },
        Gather = "gather" {
            id: i64,
            key: String,
            amount: i32,
            point: Point,
        },
        BossRelic = "boss_relic" {
            id: i64,
            species: String,
            point: Point,
            anchor: Point,
        },
        MonsterLoot = "monster_loot" {
            id: i64,
            species: String,
            point: Point,
            anchor: Point,
        },
        /// A hero died outside the arena and loses their gear.
        DeathPenalty = "death_penalty" {
            id: i64,
            killer: Option<i64>,
        },
        Expire = "expire" {
            id: i64,
        },
        AdminGive = "admin_give" {
            id: i64,
            key: String,
            tier: i32,
            count: i32,
            reply: Option<AdminReply>,
        },
        AdminAdjustGold = "admin_adjust_gold" {
            id: i64,
            amount: i64,
            reply: Option<AdminReply>,
        },
        AdminEdit = "admin_edit" {
            id: i64,
            edit: crate::game::models::inventory::AdminEdit,
            reply: AdminReply,
        },
        Changed = "changed" {
            id: i64,
        },
        EquipmentChanged = "equipment_changed" {
            id: i64,
        },
        Crafted = "crafted" {
            id: i64,
            key: String,
            tier: i32,
        },
        Gathered = "gathered" {
            id: i64,
            key: String,
            amount: i32,
        },
    }
}
