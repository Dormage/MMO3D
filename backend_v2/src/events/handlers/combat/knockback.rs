//! Push a unit away from a point, as Java `Battle.knockback` does.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, origin: Point) -> Result<Vec<Event>> {
    let Some(target) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let is_monster = target.is_monster();
    let region = target.region.clone();
    let species = target.species().map(str::to_string);
    let moved = if is_monster {
        let Some(region) = region.as_deref() else {
            return Ok(Vec::new());
        };
        let Some(map) = sim.world.map(region) else {
            return Ok(Vec::new());
        };
        let forbidden = |point: &Point| {
            sim.world
                .monster_forbidden(region, species.as_deref(), *point)
        };
        let Some(movement) = sim
            .combat
            .actor_mut(actor)
            .and_then(|target| target.movement.as_mut())
        else {
            return Ok(Vec::new());
        };
        movement.push(map, origin, sim.tick as i64, Some(&forbidden))
    } else {
        sim.world.push(actor, origin, sim.tick as i64)
    };

    let mut events = Vec::new();

    if is_monster
        && sim
            .combat
            .actor(actor)
            .and_then(|target| target.movement.as_ref())
            .is_some()
    {
        if moved {
            events.push(scheduled(sim, CombatEvent::MonsterMoveDue { actor }, 1));
        }
        events.push(super::monster_decide_due::wake(sim, actor, 30));
    }
    Ok(events)
}

fn scheduled(sim: &Sim, event: CombatEvent, delay: u64) -> Event {
    Event::Scheduled {
        at: sim.tick + delay,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(event)),
    }
}
