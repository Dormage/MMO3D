//! Routes each tick event to one handler file.

use anyhow::Result;

use crate::events::{Event, TickEvent};
use crate::sim::state::Sim;

mod combat_frames;
mod dashboard;
#[cfg(test)]
pub(crate) use combat_frames::arena_monster_entries;
pub(super) use dashboard::publish as publish_dashboard;
#[allow(clippy::module_inception)] // The route folder and its event file share the event name.
mod tick;

pub fn handle(sim: &mut Sim, event: TickEvent) -> Result<Vec<Event>> {
    match event {
        TickEvent::Tick { tick } => tick::handle(sim, tick),
        TickEvent::CombatFrames { tick, moving } => combat_frames::handle(sim, tick, moving),
    }
}
