//! Spawn the lair brood through the monster spawn events.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim) -> Result<Vec<Event>> {
    let (spawns, next_due) = sim.monsters.summon_brood(sim.tick);
    let at = (sim.tick / 5 + 1) * 5;
    let mut events: Vec<Event> = spawns
        .into_iter()
        .map(|spawn| Event::Scheduled {
            at,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterSpawn {
                actor: spawn.id,
                species: spawn.species,
                region: spawn.region,
                point: spawn.point,
                aggro: spawn.aggro,
                leash: spawn.leash,
                wander: spawn.wander,
                arena_match: None,
            })),
        })
        .collect();
    if let Some(due) = next_due {
        events.push(Event::Scheduled {
            at: due,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterPopulationDue {
                region: "dragon_lair".to_string(),
            })),
        });
    }
    Ok(events)
}
