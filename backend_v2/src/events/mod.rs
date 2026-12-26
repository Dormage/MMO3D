//! Event types and the single-threaded engine that runs them.

pub mod abilities;
pub mod admin;
pub mod arena;
pub mod chest;
pub mod combat;
pub mod connection;
pub mod engine;
pub mod event;
pub mod gathering;
pub mod handlers;
pub mod inventory;
pub mod macros;
pub mod metrics;
pub mod movement;
pub mod presentation;
pub mod quest;
pub mod queue;
pub mod session;
pub mod social;
pub mod survival;
pub mod tick;

pub use abilities::{AbilityAction, AbilityEvent};
pub use admin::{AdminEvent, AdminFailure, AdminReply};
pub use arena::ArenaEvent;
pub use chest::ChestEvent;
pub use combat::{CombatEvent, DuelOutcome};
pub use connection::ConnectionEvent;
pub use engine::Engine;
pub use event::Event;
pub use event::Phase;

use crate::game::combat::state::monster::MonsterMemory;
use crate::sim::state::Sim;

/// Schedule a combat event inside the actor's Java turn lane.
pub fn scheduled_turn(
    sim: &crate::sim::state::Sim,
    actor: i64,
    at: u64,
    phase: Phase,
    event: Event,
) -> Event {
    let Some(lane) = sim.combat.turn_lane(actor) else {
        return Event::Scheduled {
            at,
            phase,
            event: Box::new(event),
        };
    };
    Event::Scheduled {
        at,
        phase,
        event: Box::new(Event::Turn {
            lane,
            event: Box::new(event),
        }),
    }
}

/// The tick at which the actor's single monster action turn is due.
pub fn monster_think_due(sim: &Sim, actor: i64) -> Option<u64> {
    sim.combat.actor(actor).and_then(|monster| {
        monster.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == "think" => Some(*due_tick),
            _ => None,
        })
    })
}

/// Move the actor's single action turn and return its scheduled event.
///
/// A wakeup that lands before an existing turn replaces the timer. The older
/// event then sees `sim.tick < due` and stops, so extra wakeups never add a
/// second chain.
pub fn schedule_monster_think(sim: &mut Sim, actor: i64, at: u64, target: Option<i64>) -> Event {
    set_monster_think_due(sim, actor, at);
    scheduled_turn(
        sim,
        actor,
        at,
        Phase::Simulation,
        Event::Combat(CombatEvent::MonsterThinkDue { actor, target }),
    )
}

fn set_monster_think_due(sim: &mut Sim, actor: i64, due: u64) {
    let Some(monster) = sim.combat.actor_mut(actor) else {
        return;
    };
    if let Some(memory) = monster.memory.iter_mut().find(|memory| {
        matches!(
            memory,
            MonsterMemory::Timer { key, .. } if key == "think"
        )
    }) {
        *memory = MonsterMemory::Timer {
            key: "think".to_string(),
            due_tick: due,
        };
    } else {
        monster.memory.push(MonsterMemory::Timer {
            key: "think".to_string(),
            due_tick: due,
        });
    }
}
pub use gathering::GatheringEvent;
pub use inventory::{InventoryEvent, InventoryRequest};
pub use metrics::Metrics;
pub use movement::MovementEvent;
pub use quest::QuestEvent;
pub use session::SessionEvent;
pub use social::SocialEvent;
pub use survival::{SurvivalEvent, SurvivalOutcome};
pub use tick::TickEvent;
