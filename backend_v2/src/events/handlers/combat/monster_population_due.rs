//! Spawn monsters whose respawn timer is due.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, region: String) -> Result<Vec<Event>> {
    let spawns = sim.monsters.due(&region, sim.tick);
    let mut events: Vec<Event> = spawns
        .into_iter()
        .map(|spawn| {
            Event::Combat(CombatEvent::MonsterSpawn {
                actor: spawn.id,
                species: spawn.species,
                region: spawn.region,
                point: spawn.point,
                aggro: spawn.aggro,
                leash: spawn.leash,
                wander: spawn.wander,
            })
        })
        .collect();
    if let Some(due) = sim.monsters.next_due(&region) {
        events.push(Event::Scheduled {
            at: due,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterPopulationDue { region })),
        });
    }
    Ok(events)
}
