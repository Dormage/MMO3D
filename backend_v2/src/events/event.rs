use crate::events::abilities::AbilityEvent;
use crate::events::admin::AdminEvent;
use crate::events::arena::ArenaEvent;
use crate::events::chest::ChestEvent;
use crate::events::combat::CombatEvent;
use crate::events::connection::ConnectionEvent;
use crate::events::gathering::GatheringEvent;
use crate::events::inventory::InventoryEvent;
use crate::events::movement::MovementEvent;
use crate::events::quest::QuestEvent;
use crate::events::session::SessionEvent;
use crate::events::social::SocialEvent;
use crate::events::survival::SurvivalEvent;
use crate::events::tick::TickEvent;

/// The order in which scheduled events due on the same tick run.
///
/// Immediate follow-ups are still due tick 0 and run before every scheduled
/// event. Phases only order scheduled events that share a due tick.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Phase {
    Simulation,
    Cleanup,
    Unlock,
    Presentation,
}

impl Phase {
    pub const ALL: [Phase; 4] = [
        Phase::Simulation,
        Phase::Cleanup,
        Phase::Unlock,
        Phase::Presentation,
    ];

    pub fn name(self) -> &'static str {
        match self {
            Phase::Simulation => "simulation",
            Phase::Cleanup => "cleanup",
            Phase::Unlock => "unlock",
            Phase::Presentation => "presentation",
        }
    }
}

/// Every trigger in the server is one of these values.
///
/// Handlers receive an `Event` and return follow-up events. Pure reads, packet
/// formatting, and math stay ordinary functions; only state changes and
/// side effects scheduled from the loop become events.
#[derive(Debug)]
pub enum Event {
    Ability(AbilityEvent),
    Admin(AdminEvent),
    Arena(ArenaEvent),
    Chest(ChestEvent),
    Combat(CombatEvent),
    Connection(ConnectionEvent),
    Gathering(GatheringEvent),
    Inventory(InventoryEvent),
    Movement(MovementEvent),
    Quest(QuestEvent),
    Social(SocialEvent),
    Survival(SurvivalEvent),
    Tick(TickEvent),
    Session(SessionEvent),
    /// An internal wrapper. The engine inserts the inner event at `at` in
    /// `phase` and never dispatches this value.
    Scheduled {
        at: u64,
        phase: Phase,
        event: Box<Event>,
    },
    /// An actor turn event with its Java combat-map lane. The queue runs every
    /// event in an earlier lane before any later lane, then applies the normal
    /// stage priorities inside the lane.
    Turn {
        lane: (u8, u64),
        event: Box<Event>,
    },
}

impl Event {
    /// Stable dotted name used by logs and event metrics.
    pub fn name(&self) -> &'static str {
        match self {
            Event::Ability(event) => event.name(),
            Event::Admin(event) => event.name(),
            Event::Arena(event) => event.name(),
            Event::Chest(event) => event.name(),
            Event::Combat(event) => event.name(),
            Event::Connection(event) => event.name(),
            Event::Gathering(event) => event.name(),
            Event::Inventory(event) => event.name(),
            Event::Movement(event) => event.name(),
            Event::Quest(event) => event.name(),
            Event::Social(event) => event.name(),
            Event::Survival(event) => event.name(),
            Event::Tick(event) => event.name(),
            Event::Session(event) => event.name(),
            Event::Scheduled { event, .. } => event.name(),
            Event::Turn { event, .. } => event.name(),
        }
    }
}
