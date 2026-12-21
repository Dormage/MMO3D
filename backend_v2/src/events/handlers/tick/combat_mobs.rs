use anyhow::Result;

use crate::events::{Event, TickEvent};
use crate::game::services::battle;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    tick: u64,
    region: String,
    remaining: Vec<String>,
    moving: Vec<i64>,
) -> Result<Vec<Event>> {
    battle::monster_turns(sim, &region, tick as i64);
    if remaining.is_empty() {
        Ok(vec![Event::Tick(TickEvent::CombatFrames { tick, moving })])
    } else {
        Ok(vec![Event::Tick(TickEvent::CombatStart {
            tick,
            remaining: Some(remaining),
            moving,
        })])
    }
}
