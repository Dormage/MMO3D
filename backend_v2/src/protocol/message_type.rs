//! Frozen message type table, copied from `protocol/MessageType.java`.

macro_rules! message_types {
    ($($variant:ident = $value:literal,)*) => {
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
        #[repr(u16)]
        pub enum MessageType {
            $($variant = $value,)*
        }

        impl MessageType {
            pub const fn value(self) -> u16 {
                self as u16
            }

            pub fn from_value(value: u16) -> Option<Self> {
                match value {
                    $($value => Some(Self::$variant),)*
                    _ => None,
                }
            }
        }
    };
}

message_types! {
    // Authentication and lobby.
    LoginRequest = 0x0001,
    EnterWorldRequest = 0x0002,
    Ping = 0x0003,
    Pong = 0x0004,
    RegisterRequest = 0x0005,
    CreateCharacter = 0x0006,
    SessionTicket = 0x0007,
    Resume = 0x0008,
    SignOut = 0x0009,
    BotLogin = 0x000A,
    ClientHello = 0x000B,
    SwitchCharacter = 0x000C,

    // Movement.
    MoveToRequest = 0x0101,
    StopRequest = 0x0102,

    // Inventory, crafting, and auction requests.
    BuyItemRequest = 0x0201,
    SellItemRequest = 0x0202,
    EquipItemRequest = 0x0203,
    UnequipItemRequest = 0x0204,
    RefineRequest = 0x0205,
    MoveInventoryItemRequest = 0x0206,
    MoveBankItemRequest = 0x0207,
    DropItemRequest = 0x0208,
    CraftRequest = 0x0209,
    AuctionBrowseRequest = 0x020A,
    AuctionCreateOrderRequest = 0x020B,
    AuctionCancelOrderRequest = 0x020C,
    AuctionFillOrderRequest = 0x020D,
    AuctionMyOrdersRequest = 0x020E,
    InventoryRequest = 0x020F,
    AuctionHistoryRequest = 0x0210,

    // NPC, quest, travel, and stations.
    OpenNpcRequest = 0x0301,
    NpcDialogChoiceRequest = 0x0302,
    QuestAcceptRequest = 0x0303,
    QuestCompleteRequest = 0x0304,
    TeleportRequest = 0x0305,
    OpenStationRequest = 0x0306,
    StationDialogChoiceRequest = 0x0307,
    ZoneReady = 0x0308,

    // Combat, gathering, and interaction.
    AttackTargetRequest = 0x0401,
    LootItemRequest = 0x0402,
    GatherResourceRequest = 0x0403,
    InteractEntityRequest = 0x0404,
    UseGearSkillRequest = 0x0405,
    TargetEntityRequest = 0x0406,
    DuelRequest = 0x0407,
    DuelResponse = 0x0408,
    MonsterTiersRequest = 0x0409,
    ItemRulesRequest = 0x040A,

    // Chat, arena, and social.
    ChatRequest = 0x0601,
    ArenaRequest = 0x0602,
    SocialRequest = 0x0603,
    GuildRequest = 0x0604,

    // Server to client: errors and authentication.
    Error = 0x7F01,
    LoginResponse = 0x8001,
    CharacterList = 0x8002,

    // Server to client: world snapshots.
    EnterWorldSnapshot = 0x8101,
    EntitySpawn = 0x8102,
    EntityDespawn = 0x8103,
    EntityMove = 0x8104,
    EntityMovePlan = 0x8105,
    EntityStopMovement = 0x8106,
    EntityPositionCorrection = 0x8107,
    MonsterSnapshot = 0x8108,
    MonsterTiers = 0x8109,
    ItemRules = 0x810A,

    // Server to client: inventory and market.
    InventoryUpdate = 0x8201,
    GoldUpdate = 0x8202,
    EquipmentUpdate = 0x8203,
    ShopOpen = 0x8204,
    RefiningMenuOpened = 0x8205,
    RefineStarted = 0x8206,
    RefineCompleted = 0x8207,
    RefineFailed = 0x8208,
    BankUpdate = 0x8209,
    MerchantUpdate = 0x820A,
    CraftingMenuOpened = 0x820B,
    CraftStarted = 0x820C,
    CraftCompleted = 0x820D,
    CraftFailed = 0x820E,
    AuctionListings = 0x820F,
    AuctionOrderUpdate = 0x8210,
    AuctionOrderFilled = 0x8211,
    AuctionOpened = 0x8212,
    AuctionMyOrders = 0x8213,
    GroundUpdate = 0x8214,
    AuctionHistory = 0x8215,
    ChestUpdate = 0x8216,
    MarketOffers = 0x8217,

    // Server to client: NPCs and quests.
    NpcDialog = 0x8301,
    QuestUpdate = 0x8302,
    NpcLayout = 0x8303,
    TeleportLayout = 0x8304,
    SafeZones = 0x8305,
    CalmMonsters = 0x8306,
    MusicLayout = 0x8307,

    // Server to client: combat.
    CombatUpdate = 0x8401,
    LootSpawn = 0x8402,
    CombatCastStarted = 0x8403,
    EffectApplied = 0x8404,
    EffectUpdated = 0x8405,
    TargetEntityUpdate = 0x8406,
    GearSkillCooldownUpdate = 0x8407,
    EffectRemoved = 0x8408,
    CombatExecutionStarted = 0x8409,
    CombatEngagementState = 0x840A,
    PlayerStatsUpdate = 0x840B,
    DuelRequested = 0x840C,
    DuelStateUpdate = 0x840D,
    ApplicationAnimation = 0x840E,
    CombatFragment = 0x840F,

    // Server to client: zone, chat, arena, and social.
    ZoneUpdate = 0x8501,
    ChatMessage = 0x8601,
    ArenaUpdate = 0x8602,
    SocialUpdate = 0x8603,
    GuildUpdate = 0x8604,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_types_round_trip() {
        assert_eq!(
            MessageType::from_value(0x0001),
            Some(MessageType::LoginRequest)
        );
        assert_eq!(MessageType::LoginRequest.value(), 0x0001);
        assert_eq!(MessageType::Ping.value(), 0x0003);
        assert_eq!(MessageType::InventoryRequest.value(), 0x020F);
        assert_eq!(MessageType::SocialUpdate.value(), 0x8603);
        assert_eq!(MessageType::from_value(0x1234), None);
    }
}
