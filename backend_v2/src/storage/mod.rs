//! SQLite persistence. Each operation opens its own connection like the Java
//! `PlayerStore` does, so readers and the simulation thread never share one.

pub mod auction;
pub mod bots;
pub mod item_history;
pub mod market;
pub mod rename;
pub mod schema;
pub mod store;

pub use schema::{initialize, open_connection};
pub use store::{ConnectionGuard, Store};
