//! Routes each tick event to one handler file.

use anyhow::Result;

use crate::events::{Event, TickEvent};
use crate::sim::state::Sim;

mod combat_frames;
mod combat_hero;
mod combat_mobs;
mod combat_start;
mod dashboard;
pub(super) use dashboard::publish as publish_dashboard;
#[allow(clippy::module_inception)] // The route folder and its event file share the event name.
mod tick;

pub fn handle(sim: &mut Sim, event: TickEvent) -> Result<Vec<Event>> {
    match event {
        TickEvent::Tick { tick } => tick::handle(sim, tick),
        TickEvent::CombatStart {
            tick,
            remaining,
            moving,
        } => combat_start::handle(sim, tick, remaining, moving),
        TickEvent::CombatHero {
            tick,
            region,
            heroes,
            hero_index,
            remaining,
            moving,
        } => combat_hero::handle(sim, tick, region, heroes, hero_index, remaining, moving),
        TickEvent::CombatMobs {
            tick,
            region,
            remaining,
            moving,
        } => combat_mobs::handle(sim, tick, region, remaining, moving),
        TickEvent::CombatFrames { tick, moving } => combat_frames::handle(sim, tick, moving),
    }
}
