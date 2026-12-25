//! Spawn monsters whose respawn timer is due.

use std::collections::HashSet;

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, region: String) -> Result<Vec<Event>> {
    let targeted: HashSet<i64> = sim
        .combat
        .actors
        .values()
        .filter_map(|actor| {
            (actor.is_monster() && actor.target.unwrap_or(0) != 0).then_some(actor.id)
        })
        .collect();
    let changes = sim.monsters.apply_pending(&region, &targeted);
    let mut events: Vec<Event> = changes
        .removed
        .into_iter()
        .map(|actor| Event::Combat(CombatEvent::MonsterRemove { actor }))
        .collect();
    for change in changes.survivors {
        if let Some(actor) = sim.combat.actor_mut(change.id) {
            actor.home = Some(change.home);
            actor.aggro_radius = change.aggro;
            actor.leash = change.leash;
            actor.wander = change.wander;
        }
    }
    let spawns = sim.monsters.due(&region, sim.tick);
    let mut spawn_events: Vec<Event> = spawns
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
                arena_match: None,
            })
        })
        .collect();
    events.append(&mut spawn_events);
    if let Some(due) = sim.monsters.next_due(&region) {
        events.push(Event::Scheduled {
            at: due,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterPopulationDue { region })),
        });
    }
    Ok(events)
}
