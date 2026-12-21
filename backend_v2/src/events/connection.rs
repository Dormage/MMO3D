use crate::events::macros::event_enum;
use crate::ids::ConnId;

event_enum! {
    /// Socket lifecycle facts reported by the network tasks.
    pub enum ConnectionEvent ["connection"] {
        Opened = "opened" { conn: ConnId },
        Closed = "closed" { conn: ConnId },
    }
}
