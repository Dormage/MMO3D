use anyhow::Result;

use crate::events::{
    ArenaEvent, CombatEvent, Event, GatheringEvent, MovementEvent, Phase, SocialEvent,
};
use crate::game::services::session as session_service;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64) -> Result<Vec<Event>> {
    // Java's tick listener gets the one-based onTick count. Retiring expired
    // sessions first preserves the social cleanup ordering from `onTick`.
    let on_tick = tick + 1;
    let mut events: Vec<Event> = session_service::retire_expired(sim, on_tick)
        .into_iter()
        .flat_map(|id| {
            [
                Event::Combat(CombatEvent::LeaveBattleRequested { actor: id }),
                Event::Combat(CombatEvent::HeroRemoved { actor: id }),
            ]
        })
        .collect();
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
    Ok(events)
}
