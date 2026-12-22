//! Event to handler routing. Nothing calls a handler except this module.

use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub mod abilities;
pub mod admin;
pub mod combat;
pub mod connection;
pub mod gathering;
pub mod inventory;
pub mod movement;
pub mod quest;
pub mod session;
pub mod social;
pub mod tick;

pub fn dispatch(sim: &mut Sim, event: Event) -> Result<Vec<Event>> {
    match event {
        Event::Ability(event) => abilities::handle(sim, event),
        Event::Admin(event) => admin::handle(sim, event),
        Event::Combat(event) => combat::handle(sim, event),
        Event::Connection(event) => connection::handle(sim, event),
        Event::Gathering(event) => gathering::handle(sim, event),
        Event::Inventory(event) => inventory::handle(sim, event),
        Event::Movement(event) => movement::handle(sim, event),
        Event::Quest(event) => quest::handle(sim, event),
        Event::Social(event) => social::handle(sim, event),
        Event::Tick(event) => tick::handle(sim, event),
        Event::Session(event) => session::handle(sim, event),
        Event::Scheduled { .. } => anyhow::bail!("scheduled wrapper reached dispatch"),
    }
}
