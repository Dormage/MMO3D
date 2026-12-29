use crate::events::macros::event_enum;
use crate::ids::ConnId;

event_enum! {
    /// The ranked arena queue, matches, and their periodic timers.
    pub enum ArenaEvent ["arena"] {
        /// A decoded `ARENA_REQUEST`: list, queue, confirm, decline, watch, or
        /// leave the spectator camera.
        Requested = "requested" {
            conn: ConnId,
            op: u8,
            id: i64,
        },
        /// Pairing and confirmation at the start of a tick.
        Before = "before" {
            tick: u64,
        },
        /// Match timeout, defeat settlement, and delayed exit at cleanup.
        After = "after" {
            tick: u64,
        },
    }
}
