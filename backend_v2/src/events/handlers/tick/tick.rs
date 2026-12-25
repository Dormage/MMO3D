use anyhow::Result;

use crate::events::{
    ArenaEvent, CombatEvent, Event, GatheringEvent, MovementEvent, Phase, SocialEvent,
    SurvivalEvent,
};
use crate::game::services::session as session_service;
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64) -> Result<Vec<Event>> {
    // Java's tick listener gets the one-based onTick count. Each expired
    // session is fully retired, including battle cleanup, before the next
    // session and before social tick.
    let on_tick = tick + 1;
    let expired: Vec<ConnId> = sim
        .sessions
        .iter()
        .filter(|(_, session)| session.expires != 0 && on_tick >= session.expires)
        .map(|(conn, _)| *conn)
        .collect();
    let mut events = Vec::new();
    for conn in expired {
        let Some(mut session) = sim.sessions.shift_remove(&conn) else {
            continue;
        };
        session_service::retire(sim, &mut session);
        events.extend(crate::events::handlers::dispatch_immediate(
            sim,
            Event::Combat(CombatEvent::LeaveBattleRequested {
                actor: session.character_id,
            }),
            |_| false,
        ));
        events.extend(crate::events::handlers::dispatch_immediate(
            sim,
            Event::Combat(CombatEvent::HeroRemoved {
                actor: session.character_id,
            }),
            |_| false,
        ));
    }
    events.push(Event::Social(SocialEvent::Tick { tick: on_tick }));
    events.push(Event::Arena(ArenaEvent::Before { tick: on_tick }));
    events.push(Event::Movement(MovementEvent::Tick { tick: tick as i64 }));
    events.push(Event::Combat(CombatEvent::RaidTick {}));
    if on_tick % 5 == 0 {
        // The resource refill runs after population advance and before hero
        // turns, matching the Java five tick step.
        events.push(Event::Scheduled {
            at: tick,
            phase: Phase::Simulation,
            event: Box::new(Event::Gathering(GatheringEvent::Respawn { tick: on_tick })),
        });
    }
    if tick == 0 {
        for region in sim.monsters.regions() {
            events.push(Event::Combat(CombatEvent::MonsterPopulationDue { region }));
        }
    }
    events.push(Event::Scheduled {
        at: tick,
        phase: Phase::Cleanup,
        event: Box::new(Event::Arena(ArenaEvent::After { tick: on_tick })),
    });
    events.push(Event::Scheduled {
        at: tick,
        phase: Phase::Cleanup,
        event: Box::new(Event::Survival(SurvivalEvent::After { tick: on_tick })),
    });
    Ok(events)
}
