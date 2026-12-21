//! Advance one monster along its route and keep the movement chain alive.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::geometry::distance;
use crate::game::models::movement::advance;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let dead = actor_ref.dead || actor_ref.hp <= 0;
    let acting = actor_ref.action.as_ref().is_some_and(|action| {
        !action.resolved && !action.interrupted && action.resolve_tick > sim.tick
    });
    let hold_until = actor_ref.memory.iter().find_map(|memory| match memory {
        crate::game::combat::state::monster::MonsterMemory::Timer { key, due_tick }
            if key == "hold" =>
        {
            Some(*due_tick)
        }
        _ => None,
    });
    let held = actor_ref.stunned()
        || actor_ref.count("nature_root") > 0
        || hold_until.is_some_and(|until| sim.tick < until);
    let target = actor_ref.target;
    let active = actor_ref
        .movement
        .as_ref()
        .is_some_and(|movement| movement.is_moving());
    let mut movement = actor_ref.movement.clone();
    if dead {
        stop(sim, actor);
        return Ok(Vec::new());
    }
    if acting || held {
        // Java's population keeps the motion object while `hold` is set and
        // resumes the same path afterward. Keep it here and check next tick.
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterMoveDue { actor },
            1,
        )]);
    }
    if !active {
        return Ok(Vec::new());
    }
    let Some(current) = movement.as_mut() else {
        return Ok(Vec::new());
    };
    let mut candidate = current.clone();
    let result = advance(&mut candidate, sim.tick as i64);
    let point = candidate.position();
    if blocked_by_monster(sim, actor, point) {
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterMoveDue { actor },
            1,
        )]);
    }
    let movement = Some(candidate);
    if let Some(actor_mut) = sim.combat.actor_mut(actor) {
        actor_mut.point = Some(point);
        actor_mut.movement = movement;
    }
    if result.arrived {
        let idle = sim.tick + 120 + actor.unsigned_abs() % 330;
        super::monster_decide_due::set_wander_due(sim, actor, idle);
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterThinkDue { actor, target },
            0,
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

fn blocked_by_monster(sim: &Sim, actor: i64, next: Point) -> bool {
    let Some(monster) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(current) = monster.point else {
        return false;
    };
    sim.combat.actors.values().any(|other| {
        if other.id == actor || !other.is_monster() || other.dead || other.hp <= 0 {
            return false;
        }
        let Some(other_point) = other.point else {
            return false;
        };
        let gap = monster.radius + other.radius + 0.1;
        let next_gap = distance(next, other_point);
        next_gap < gap && next_gap < distance(current, other_point)
    })
}

fn stop(sim: &mut Sim, actor: i64) {
    if let Some(actor_mut) = sim.combat.actor_mut(actor)
        && let Some(movement) = actor_mut.movement.as_mut()
    {
        movement.stop_moving(sim.tick as i64);
    }
}
