//! Advance one monster along its route and keep the movement chain alive.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::state::CombatWorld;
use crate::game::models::movement::{MovementOwner, MovementState, advance};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        stop(sim, actor);
        return Ok(Vec::new());
    }
    let Some(mut movement) = actor_ref.movement.clone() else {
        return Ok(Vec::new());
    };
    if movement.owner() == MovementOwner::Forced {
        let result = advance(&mut movement, sim.tick as i64);
        commit(sim, actor, &movement);
        if result.arrived {
            return Ok(Vec::new());
        }
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterMoveDue { actor },
            1,
        )]);
    }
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
    if acting || held {
        // Java's population keeps the motion object while `hold` is set and
        // resumes the same path afterward. Keep it here and check next tick.
        return Ok(vec![scheduled(
            sim,
            CombatEvent::MonsterMoveDue { actor },
            1,
        )]);
    }
    if !movement.is_moving() {
        return Ok(Vec::new());
    }

    if let Some(next) = movement.next_step()
        && blocked_by_monster(sim, actor, movement.position(), next)
    {
        let path = detour_route(sim, actor, &movement);
        let mut events = Vec::new();
        match path {
            Some(path) => {
                movement.start_moving_along(MovementOwner::MonsterAi, &path, sim.tick as i64)
            }
            None => movement.stop_moving(sim.tick as i64),
        }
        events.push(super::monster_decide_due::wake(sim, actor, 30));
        if !movement.is_moving() {
            commit(sim, actor, &movement);
            return Ok(events);
        }
        let still_blocked = movement
            .next_step()
            .is_some_and(|next| blocked_by_monster(sim, actor, movement.position(), next));
        if still_blocked {
            commit(sim, actor, &movement);
            events.push(scheduled(sim, CombatEvent::MonsterMoveDue { actor }, 1));
            return Ok(events);
        }
    }

    let result = advance(&mut movement, sim.tick as i64);
    commit(sim, actor, &movement);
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

fn detour_route(sim: &mut Sim, actor: i64, movement: &MovementState) -> Option<Vec<Point>> {
    let actor_ref = sim.combat.actor(actor)?;
    let region = actor_ref.region.clone()?;
    let species = actor_ref.species().map(str::to_string);
    let home = actor_ref.home;
    let limit = if actor_ref.target.is_some() || actor_ref.returning() {
        actor_ref.leash * 2.0
    } else {
        actor_ref.wander
    };
    let reach = actor_ref.target.and_then(|_| {
        actor_ref
            .species()
            .and_then(|species| sim.catalogs.combat.monster(species))
            .map(|definition| definition.reach + actor_ref.radius)
    });
    let goal = movement.goal()?;
    let current = movement.position();
    let combat = &sim.combat;
    sim.world.monster_detour_route_for(
        &region,
        species.as_deref(),
        movement.anchor(),
        goal,
        home,
        limit,
        reach,
        &|point| blocked_in(combat, actor, current, *point),
    )
}

fn commit(sim: &mut Sim, actor: i64, movement: &MovementState) {
    if let Some(actor_mut) = sim.combat.actor_mut(actor) {
        actor_mut.point = Some(movement.position());
        actor_mut.movement = Some(movement.clone());
    }
}

fn scheduled(sim: &Sim, event: CombatEvent, delay: u64) -> Event {
    let at = sim.tick + delay;
    match &event {
        CombatEvent::MonsterThinkDue { actor, .. } => {
            crate::events::scheduled_turn(sim, *actor, at, Phase::Simulation, Event::Combat(event))
        }
        _ => Event::Scheduled {
            at,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(event)),
        },
    }
}

fn blocked_by_monster(sim: &Sim, actor: i64, current: Point, next: Point) -> bool {
    blocked_in(&sim.combat, actor, current, next)
}

pub(super) fn blocked_in(world: &CombatWorld, actor: i64, current: Point, next: Point) -> bool {
    let Some(monster) = world.actor(actor) else {
        return false;
    };
    let monster_radius = (monster.radius * 1000.0).round() as i64;
    world.actors.values().any(|other| {
        if other.id == actor || !other.is_monster() || other.dead || other.hp <= 0 {
            return false;
        }
        if other.region != monster.region || other.arena_match != monster.arena_match {
            return false;
        }
        let Some(other_movement) = other.movement.as_ref() else {
            return false;
        };
        let other_point = other_movement.position();
        let other_radius = (other.radius * 1000.0).round() as i64;
        let gap = monster_radius + other_radius + 100;
        let next_squared = distance_squared_mm(next, other_point);
        let current_squared = distance_squared_mm(current, other_point);
        next_squared < gap * gap && next_squared < current_squared
    })
}

fn distance_squared_mm(a: Point, b: Point) -> i64 {
    let height = a.height as i64 - b.height as i64;
    a.horizontal().distance_squared(b.horizontal()) + height * height
}

fn stop(sim: &mut Sim, actor: i64) {
    if let Some(actor_mut) = sim.combat.actor_mut(actor)
        && let Some(movement) = actor_mut.movement.as_mut()
    {
        movement.stop_moving(sim.tick as i64);
    }
}
