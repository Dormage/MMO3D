//! Rust event-based backend for the MMO3D server.
//!
//! The frozen wire protocol and SQLite schema match the Java server. A single
//! simulation thread owns game state; every state change enters through the
//! event engine.

pub mod admin;
pub mod clock;
pub mod config;
pub mod content;
pub mod events;
pub mod game;
pub mod ids;
pub mod net;
pub mod protocol;
pub mod runtime;
pub mod security;
pub mod sim;
pub mod storage;
