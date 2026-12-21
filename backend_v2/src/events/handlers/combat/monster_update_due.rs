//! Compatibility event that runs the heartbeat and regeneration phases together.
//!
//! Production schedules `MonsterHeartbeatDue`, effect ticks, `MonsterThinkDue`,
//! and `MonsterRegenDue` separately so they keep Java's turn order.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if !sim.tick.is_multiple_of(5) {
        return Ok(vec![Event::Scheduled {
            at: sim.tick.div_ceil(5) * 5,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterUpdateDue { actor })),
        }]);
    }
    let mut events = super::monster_turn::heartbeat(sim, actor, sim.tick);
    events.extend(super::monster_turn::regenerate(sim, actor, sim.tick));
    events.push(Event::Scheduled {
        at: (sim.tick / 5 + 1) * 5,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterUpdateDue { actor })),
    });
    Ok(events)
}
