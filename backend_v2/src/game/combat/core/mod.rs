//! Combat rules that do not depend on a content key.
//!
//! Ability, effect, and monster files own the numbers and the conditions.
//! This module owns order, timing, geometry, and the shared damage pipeline.

pub mod actions;
pub mod cleanup;
pub mod context;
pub mod damage;
pub mod effects;
pub mod geometry;
pub mod stats;
pub mod time;
pub mod travel;
