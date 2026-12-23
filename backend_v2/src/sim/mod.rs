//! The simulation side of the server. A single thread owns all game state.
//!
//! Network tasks decode frames and send events over a channel. The simulation
//! thread folds those events into the engine queue and drains them from the
//! tick loop.

pub mod dashboard;
pub mod run;
pub mod state;
pub mod status;

pub use state::Sim;
pub use status::LiveStatus;

use std::sync::mpsc::Sender;

use crate::events::Event;

pub enum SimInput {
    Event(Event),
    Shutdown,
}

/// Cloneable sender used by network and admin tasks to reach the loop.
#[derive(Clone)]
pub struct SimHandle {
    input: Sender<SimInput>,
}

impl SimHandle {
    pub fn new(input: Sender<SimInput>) -> Self {
        Self { input }
    }

    pub fn send(&self, event: Event) {
        let name = event.name();
        if self.input.send(SimInput::Event(event)).is_err() {
            eprintln!("[sim] loop is gone; dropped event {name}");
        }
    }

    pub fn shutdown(&self) {
        let _ = self.input.send(SimInput::Shutdown);
    }
}
