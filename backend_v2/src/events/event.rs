use crate::events::abilities::AbilityEvent;
use crate::events::combat::CombatEvent;
use crate::events::connection::ConnectionEvent;
use crate::events::inventory::InventoryEvent;
use crate::events::movement::MovementEvent;
use crate::events::session::SessionEvent;
use crate::events::tick::TickEvent;

/// Every trigger in the server is one of these values.
///
/// Handlers receive an `Event` and return follow-up events. Pure reads, packet
/// formatting, and math stay ordinary functions; only state changes and
/// side effects scheduled from the loop become events.
#[derive(Debug)]
pub enum Event {
    Ability(AbilityEvent),
    Combat(CombatEvent),
    Connection(ConnectionEvent),
    Inventory(InventoryEvent),
    Movement(MovementEvent),
    Tick(TickEvent),
    Session(SessionEvent),
}

impl Event {
    /// Stable dotted name used by logs and event metrics.
    pub fn name(&self) -> &'static str {
        match self {
            Event::Ability(event) => event.name(),
            Event::Combat(event) => event.name(),
            Event::Connection(event) => event.name(),
            Event::Inventory(event) => event.name(),
            Event::Movement(event) => event.name(),
            Event::Tick(event) => event.name(),
            Event::Session(event) => event.name(),
        }
    }
}
