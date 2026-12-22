//! Routes gathering requests and the resource respawn clock.

use anyhow::Result;

use crate::events::{Event, GatheringEvent};
use crate::sim::state::Sim;

mod advance;
mod begin;
mod common;
mod request;
mod respawn;

#[cfg(test)]
mod tests;

pub fn handle(sim: &mut Sim, event: GatheringEvent) -> Result<Vec<Event>> {
    match event {
        GatheringEvent::Request { actor, resource } => request::handle(sim, actor, resource),
        GatheringEvent::Begin { actor, resource } => begin::handle(sim, actor, resource),
        GatheringEvent::Respawn { .. } => respawn::handle(sim),
    }
}

/// Run one complete gathering request now for the packet command.
pub(crate) fn request(sim: &mut Sim, actor: i64, resource: i64) -> Vec<Event> {
    request::handle(sim, actor, resource).unwrap_or_else(|error| {
        eprintln!("[gathering] request failed: {error:#}");
        Vec::new()
    })
}

/// Advance one hero's work during its combat turn.
pub(crate) fn advance_work(sim: &mut Sim, actor: i64) -> Vec<Event> {
    advance::handle(sim, actor)
}
