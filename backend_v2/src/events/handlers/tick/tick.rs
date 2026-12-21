use anyhow::Result;

use crate::events::{CombatEvent, Event, MovementEvent};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64) -> Result<Vec<Event>> {
    let mut events = vec![
        Event::Movement(MovementEvent::Tick { tick: tick as i64 }),
        Event::Combat(CombatEvent::RaidTick {}),
    ];
    if tick == 0 {
        for region in sim.monsters.regions() {
            events.push(Event::Combat(CombatEvent::MonsterPopulationDue { region }));
        }
    }
    Ok(events)
}
