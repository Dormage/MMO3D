use crate::events::macros::event_enum;

event_enum! {
    /// Resource gathering commands and maintenance.
    pub enum GatheringEvent ["gathering"] {
        /// A client request after session checks. Cancels the old action before
        /// the selected node is validated, matching `Gathering.request`.
        Request = "request" {
            actor: i64,
            resource: i64,
        },
        /// Validate the tool and node, start the approach, and bind the work.
        Begin = "begin" {
            actor: i64,
            resource: i64,
        },
        /// Refill depleted nodes due at the current simulation tick.
        Respawn = "respawn" {
            tick: u64,
        },
    }
}
