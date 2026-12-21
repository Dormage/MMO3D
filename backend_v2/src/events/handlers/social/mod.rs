//! Routes social events to one handler file per action.

use anyhow::Result;

use crate::events::{Event, SocialEvent};
use crate::sim::state::Sim;

mod tick;

pub fn handle(sim: &mut Sim, event: SocialEvent) -> Result<Vec<Event>> {
    match event {
        SocialEvent::Tick { tick } => tick::handle(sim, tick),
    }
}
