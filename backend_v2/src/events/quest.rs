use crate::events::macros::event_enum;
use crate::game::services::quest::Cause;

event_enum! {
    /// Player quest state changes. Packet validation and proximity checks stay
    /// in the session module before these domain events run.
    pub enum QuestEvent ["quest"] {
        Progress = "progress" {
            id: i64,
            cause: Cause,
            target: String,
            tier: Option<i32>,
            quantity: i32,
        },
        TalkRequested = "talk_requested" {
            id: i64,
            npc: i32,
        },
        AcceptRequested = "accept_requested" {
            id: i64,
            quest: String,
            npc: i32,
        },
        CompleteRequested = "complete_requested" {
            id: i64,
            quest: String,
            npc: i32,
        },
        Reject = "reject" {
            id: i64,
            reason: String,
        },
        TouchInventory = "touch_inventory" {
            id: i64,
        },
    }
}
