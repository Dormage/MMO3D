//! Event types and the single-threaded engine that runs them.

pub mod abilities;
pub mod admin;
pub mod arena;
pub mod combat;
pub mod connection;
pub mod engine;
pub mod event;
pub mod from_packet;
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
pub mod tick;

pub use abilities::{AbilityAction, AbilityEvent};
pub use admin::{AdminEvent, AdminFailure, AdminReply};
pub use arena::ArenaEvent;
pub use combat::{CombatEvent, DuelOutcome};
pub use connection::ConnectionEvent;
pub use engine::Engine;
pub use event::Event;
pub use event::Phase;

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
pub use from_packet::from_client_packet;
pub use gathering::GatheringEvent;
pub use inventory::{InventoryEvent, InventoryRequest};
pub use metrics::Metrics;
pub use movement::MovementEvent;
pub use quest::QuestEvent;
pub use session::SessionEvent;
pub use social::SocialEvent;
pub use tick::TickEvent;
