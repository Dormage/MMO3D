use anyhow::Result;

use crate::events::{Event, TickEvent};
use crate::game::services::battle;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    tick: u64,
    remaining: Option<Vec<String>>,
    moving: Vec<i64>,
) -> Result<Vec<Event>> {
    let mut regions = match remaining {
        Some(regions) => regions,
        None => {
            let mut active: Vec<String> = sim
                .heroes
                .keys()
                .filter_map(|id| sim.world.snapshot(*id))
                .filter(|snapshot| {
                    !sim.sessions
                        .values()
                        .any(|session| session.character_id == snapshot.id && session.transferring)
                })
                .map(|snapshot| snapshot.region)
                .collect();
            active.sort();
            active.dedup();
            active
        }
    };
    if regions.is_empty() {
        return Ok(vec![Event::Tick(TickEvent::CombatFrames { tick, moving })]);
    }
    let region = regions.remove(0);
    let heroes = battle::region_members(sim, &region);
    if heroes.is_empty() {
        return Ok(vec![Event::Tick(TickEvent::CombatMobs {
            tick,
            region,
            remaining: regions,
            moving,
        })]);
    }
    Ok(vec![Event::Tick(TickEvent::CombatHero {
        tick,
        region,
        heroes,
        hero_index: 0,
        remaining: regions,
        moving,
    })])
}
