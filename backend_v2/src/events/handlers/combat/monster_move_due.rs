//! Advance one monster along its route and keep the movement chain alive.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::models::movement::advance;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let dead = actor_ref.dead || actor_ref.hp <= 0;
    let acting = actor_ref.action.is_some();
    let controlled = actor_ref.controlled(&sim.catalogs.combat);
    let target = actor_ref.target;
    let active = actor_ref
        .movement
        .as_ref()
        .is_some_and(|movement| movement.is_moving());
    let mut movement = actor_ref.movement.clone();
    if dead || acting {
        stop(sim, actor);
        return Ok(Vec::new());
    }
    if controlled {
        stop(sim, actor);
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterThinkDue { actor, target },
            40,
        )]);
    }
    if !active {
        return Ok(Vec::new());
    }
    let Some(current) = movement.as_mut() else {
        return Ok(Vec::new());
    };
    let result = advance(current, sim.tick as i64);
    let point = current.position();
    let movement = movement.expect("movement state");
    if let Some(actor_mut) = sim.combat.actor_mut(actor) {
        actor_mut.point = Some(point);
        actor_mut.movement = Some(movement);
    }
    if result.arrived {
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterThinkDue { actor, target },
            1,
        )]);
    }
    Ok(vec![scheduled(
        sim,
        CombatEvent::MonsterMoveDue { actor },
        1,
    )])
}

fn scheduled(sim: &Sim, event: CombatEvent, delay: u64) -> Event {
    Event::Scheduled {
        at: sim.tick + delay,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(event)),
    }
}

fn stop(sim: &mut Sim, actor: i64) {
    if let Some(actor_mut) = sim.combat.actor_mut(actor)
        && let Some(movement) = actor_mut.movement.as_mut()
    {
        movement.stop_moving(sim.tick as i64);
    }
}
