use anyhow::Result;

use crate::events::{Event, MovementEvent, TickEvent};
use crate::game::services::session as session_service;
use crate::ids::ConnId;
use crate::sim::state::Sim;

/// Tick listener. `tick` is Java's `onTick` value (`GameLoop.getTickCount()+1`).
pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    retire_expired(sim, tick);
    if tick.is_multiple_of(200) {
        let ids: Vec<i64> = sim
            .sessions
            .values()
            .map(|session| session.character_id)
            .collect();
        session_service::save_positions(sim, ids);
    }
    if tick.is_multiple_of(5) {
        return Ok(vec![Event::Tick(TickEvent::CombatStart {
            tick,
            remaining: None,
            moving,
        })]);
    }
    Ok(moving
        .into_iter()
        .map(|id| {
            Event::Movement(MovementEvent::Advance {
                id,
                tick: tick.saturating_sub(1) as i64,
            })
        })
        .collect())
}

fn retire_expired(sim: &mut Sim, tick: u64) {
    let expired: Vec<ConnId> = sim
        .sessions
        .iter()
        .filter(|(_, session)| session.expires != 0 && tick >= session.expires)
        .map(|(key, _)| *key)
        .collect();
    for key in expired {
        if let Some(session) = sim.sessions.remove(&key) {
            session_service::retire(sim, &session);
        }
    }
}
