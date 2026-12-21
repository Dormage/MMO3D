use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{Event, TickEvent};
use crate::game::services::session as session_service;
use crate::sim::state::Sim;

/// Tick listener. `tick` is Java's `onTick` value (`GameLoop.getTickCount()+1`).
pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    let mut events = Vec::new();
    if tick.is_multiple_of(200) {
        let ids: Vec<i64> = sim
            .sessions
            .values()
            .map(|session| session.character_id)
            .collect();
        session_service::save_positions(sim, ids);
    }
    events.push(Event::Scheduled {
        at: sim.tick,
        phase: Phase::Presentation,
        event: Box::new(Event::Tick(TickEvent::CombatFrames { tick, moving })),
    });
    Ok(events)
}
