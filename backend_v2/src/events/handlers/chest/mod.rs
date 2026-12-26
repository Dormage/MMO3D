//! Routes each chest event to one handler file.

use anyhow::Result;

use crate::events::{ChestEvent, Event};
use crate::sim::state::Sim;

mod changed;
mod common;
mod despawn;
mod open;
mod take;
#[cfg(test)]
mod tests;

pub(crate) use common::REACH;

pub fn handle(sim: &mut Sim, event: ChestEvent) -> Result<Vec<Event>> {
    match event {
        ChestEvent::Open { hero, chest } => open::handle(sim, hero, chest),
        ChestEvent::Take {
            request,
            chest,
            uid,
            dest,
        } => take::one(sim, request, chest, uid, &dest),
        ChestEvent::TakeAll { request, chest } => take::all(sim, request, chest),
        ChestEvent::Close { hero, chest } => {
            if let Some(open) = sim.chests.get_mut(&chest) {
                open.viewers.remove(&hero);
            }
            Ok(Vec::new())
        }
        ChestEvent::Changed { chest } => changed::handle(sim, chest),
        ChestEvent::Despawn { chest } => despawn::handle(sim, chest),
    }
}
