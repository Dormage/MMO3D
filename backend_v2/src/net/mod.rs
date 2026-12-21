//! Network tasks that own sockets and translate frames to cycle events.

pub mod connection;
pub mod registry;
pub mod server;

pub use registry::{ConnectionRegistry, Outbound};
pub use server::serve;
