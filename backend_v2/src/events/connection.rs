use crate::events::macros::event_enum;
use crate::ids::ConnId;

event_enum! {
    /// Socket lifecycle facts reported by the network tasks.
    pub enum ConnectionEvent ["connection"] {
        /// `local` is true when the peer runs on the server's own machine.
        Opened = "opened" { conn: ConnId, local: bool },
        Closed = "closed" { conn: ConnId },
    }
}
