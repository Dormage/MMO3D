//! The combat domain.
//!
//! `state` holds plain data, `core` owns the shared rules, and the three
//! plugin folders hold per-key behavior. Event handlers are under
//! `events::handlers::combat`.

pub mod abilities;
pub mod core;
pub mod effects;
pub mod frame;
pub mod monsters;
pub mod raid;
pub mod state;
