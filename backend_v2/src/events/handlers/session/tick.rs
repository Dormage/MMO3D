use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event, TickEvent};
use crate::game::services::session as session_service;
use crate::ids::ConnId;
use crate::sim::state::Sim;

/// Tick listener. `tick` is Java's `onTick` value (`GameLoop.getTickCount()+1`).
pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    let mut events: Vec<Event> = retire_expired(sim, tick)
        .into_iter()
        .flat_map(|id| {
            [
                Event::Combat(CombatEvent::LeaveBattleRequested { actor: id }),
                Event::Combat(CombatEvent::HeroRemoved { actor: id }),
            ]
        })
        .collect();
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

fn retire_expired(sim: &mut Sim, tick: u64) -> Vec<i64> {
    let expired: Vec<ConnId> = sim
        .sessions
        .iter()
        .filter(|(_, session)| session.expires != 0 && tick >= session.expires)
        .map(|(key, _)| *key)
        .collect();
    let mut retired = Vec::new();
    for key in expired {
        if let Some(session) = sim.sessions.remove(&key) {
            session_service::retire(sim, &session);
            retired.push(session.character_id);
        }
    }
    retired
}
