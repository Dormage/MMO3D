use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::{actions, geometry::distance};
use crate::game::combat::monsters::{self, MonsterCtx, MonsterStep};
use crate::game::combat::state::action::ActionSource;
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::models::movement::{MovementOwner, MovementState};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

const HOME_EPSILON: f64 = 0.5;
const WANDER_PERIOD: u64 = 100;

fn retry(sim: &Sim, actor: i64, target: Option<i64>, delay: u64) -> Vec<Event> {
    vec![think_due(sim, actor, target, delay)]
}

fn think_due(sim: &Sim, actor: i64, target: Option<i64>, delay: u64) -> Event {
    Event::Scheduled {
        at: sim.tick + delay,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
            actor,
            target,
        })),
    }
}

pub(super) fn handle(sim: &mut Sim, actor: i64, target_hint: Option<i64>) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 || actions::cast_action(actor_ref).is_some() {
        return Ok(Vec::new());
    }
    let mut target = actor_ref.target.or(target_hint);
    if let Some(target_id) = target {
        if !sim.combat.hostile(actor, target_id) || outside_leash(sim, actor, target_id) {
            clear_target(sim, actor);
            target = None;
        } else if let Some(actor_mut) = sim.combat.actor_mut(actor) {
            if actor_mut.target != Some(target_id) {
                actor_mut.target = Some(target_id);
                actor_mut.target_generation += 1;
            }
            actor_mut.set_returning(false);
        }
    }
    if target.is_none()
        && sim
            .combat
            .actor(actor)
            .is_some_and(|monster| monster.returning())
    {
        return return_home(sim, actor);
    }
    let actor_ref = match sim.combat.actor(actor) {
        Some(actor_ref) => actor_ref,
        None => return Ok(Vec::new()),
    };
    let catalog = sim.catalogs.combat.clone();
    if actor_ref.controlled(&catalog) {
        return Ok(retry(sim, actor, target, 40));
    }
    let line_of_sight = actor_ref.region.as_deref().is_none_or(|region| {
        let (Some(actor_point), Some(target_point)) = (
            actor_ref.point,
            target
                .and_then(|target| sim.combat.actor(target))
                .and_then(|target| target.point),
        ) else {
            return true;
        };
        sim.world.clear(region, actor_point, target_point)
    });
    let ctx = MonsterCtx {
        world: &sim.combat,
        navigation: &sim.world,
        catalog: &catalog,
        actor,
        target,
        now: sim.tick,
        line_of_sight,
    };
    let step = actor_ref
        .species()
        .and_then(monsters::get)
        .map(|behavior| behavior.think(&ctx))
        .unwrap_or_else(|| monsters::default_step(&ctx));
    let ready = sim.tick >= actor_ref.next_attack;
    match step {
        MonsterStep::Wait => {
            if target.is_none() {
                if actor_moving(sim, actor) {
                    return Ok(vec![think_due(sim, actor, None, 30)]);
                }
                return idle(sim, actor);
            }
            stop_movement(sim, actor);
            Ok(retry(sim, actor, target, 40))
        }
        MonsterStep::Chase => {
            let events = chase(sim, actor, target)?;
            if actor_moving(sim, actor) {
                Ok(events)
            } else {
                clear_target(sim, actor);
                return_home(sim, actor)
            }
        }
        MonsterStep::Target { target } => {
            if let Some(actor_mut) = sim.combat.actor_mut(actor)
                && actor_mut.target.is_none()
            {
                actor_mut.target = Some(target);
                actor_mut.target_generation += 1;
                actor_mut.set_returning(false);
            }
            Ok(retry(sim, actor, Some(target), 1))
        }
        MonsterStep::Attack { .. } | MonsterStep::Skill { .. } if !ready => {
            stop_movement(sim, actor);
            Ok(retry(sim, actor, target, 40))
        }
        MonsterStep::Attack {
            ability_key,
            target,
        } => {
            stop_movement(sim, actor);
            start(sim, actor, 0, &ability_key, target, target_hint)
        }
        MonsterStep::Skill {
            ability_key,
            target,
        } => {
            stop_movement(sim, actor);
            start(
                sim,
                actor,
                1,
                &ability_key,
                target.unwrap_or_default(),
                target_hint,
            )
        }
    }
}

fn clear_target(sim: &mut Sim, actor: i64) {
    if let Some(monster) = sim.combat.actor_mut(actor) {
        if monster.target.take().is_some() {
            monster.target_generation += 1;
        }
        if monster.is_monster() {
            monster.set_returning(true);
        }
    }
}

fn outside_leash(sim: &Sim, actor: i64, target: i64) -> bool {
    let Some(monster) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_point) = sim.combat.actor(target).and_then(|target| target.point) else {
        return false;
    };
    if monster
        .region
        .as_deref()
        .is_some_and(|region| sim.world.monster_sanctuary(region, target_point))
    {
        return true;
    }
    let Some(home) = monster.home else {
        return false;
    };
    distance(home, target_point) > monster.leash
}

fn return_home(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(monster) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let Some(home) = monster.home else {
        if let Some(monster) = sim.combat.actor_mut(actor) {
            monster.set_returning(false);
        }
        return Ok(retry(sim, actor, None, 40));
    };
    let Some(point) = monster.point else {
        return Ok(retry(sim, actor, None, 40));
    };
    if distance(point, home) <= HOME_EPSILON {
        if let Some(monster) = sim.combat.actor_mut(actor) {
            monster.set_returning(false);
        }
        return Ok(retry(sim, actor, None, 1));
    }
    let leash = monster.leash;
    move_to_point(sim, actor, home, None, leash)
}

fn idle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(monster) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let Some(home) = monster.home else {
        stop_movement(sim, actor);
        return Ok(retry(sim, actor, None, 40));
    };
    let Some(point) = monster.point else {
        return Ok(retry(sim, actor, None, 40));
    };
    let wander = monster.wander;
    if wander <= 0.0 {
        stop_movement(sim, actor);
        return Ok(retry(sim, actor, None, 40));
    }
    let due = match wander_due(sim, actor) {
        Some(due) => due,
        None => {
            let due = sim.tick + 50 + (actor.unsigned_abs() % 250);
            set_wander_due(sim, actor, due);
            stop_movement(sim, actor);
            return Ok(retry(sim, actor, None, due - sim.tick));
        }
    };
    if sim.tick < due {
        return Ok(retry(sim, actor, None, due - sim.tick));
    }
    set_wander_due(sim, actor, sim.tick + WANDER_PERIOD);
    for attempt in 0_u64..8 {
        let seed = sim
            .tick
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(actor.unsigned_abs())
            .wrapping_add(attempt.wrapping_mul(2_862_933_555_777_941_757));
        let candidate = wander_point(home, wander, seed);
        if distance(home, candidate) > wander || distance(point, candidate) < 1.0 {
            continue;
        }
        let events = move_to_point(sim, actor, candidate, None, wander)?;
        if actor_moving(sim, actor) {
            return Ok(events);
        }
    }
    Ok(retry(sim, actor, None, WANDER_PERIOD))
}

fn wander_due(sim: &Sim, actor: i64) -> Option<u64> {
    sim.combat.actor(actor).and_then(|monster| {
        monster.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == "wander" => Some(*due_tick),
            _ => None,
        })
    })
}

fn set_wander_due(sim: &mut Sim, actor: i64, due: u64) {
    let Some(monster) = sim.combat.actor_mut(actor) else {
        return;
    };
    if let Some(memory) = monster.memory.iter_mut().find(|memory| {
        matches!(
            memory,
            MonsterMemory::Timer { key, .. } if key == "wander"
        )
    }) {
        *memory = MonsterMemory::Timer {
            key: "wander".to_string(),
            due_tick: due,
        };
    } else {
        monster.memory.push(MonsterMemory::Timer {
            key: "wander".to_string(),
            due_tick: due,
        });
    }
}

fn wander_point(home: Point, radius: f64, seed: u64) -> Point {
    let span = (radius * 1000.0).round().max(1.0) as u64;
    let width = span * 2 + 1;
    let dx = (seed % width) as i64 - span as i64;
    let dy = ((seed >> 32) % width) as i64 - span as i64;
    Point::new(
        home.x.saturating_add(dx as i32),
        home.y.saturating_add(dy as i32),
        home.height,
    )
}

fn actor_moving(sim: &Sim, actor: i64) -> bool {
    sim.combat
        .actor(actor)
        .and_then(|monster| monster.movement.as_ref())
        .is_some_and(|movement| movement.is_moving())
}

fn start(
    sim: &mut Sim,
    actor: i64,
    slot: u8,
    ability_key: &str,
    target: i64,
    hint: Option<i64>,
) -> Result<Vec<Event>> {
    match actions::start(
        sim,
        actor,
        ActionSource::Monster,
        slot,
        ability_key,
        Some(target),
    ) {
        Ok(events) => Ok(events),
        Err(message)
            if message == "Target is not hostile"
                || message == "Target out of range"
                || message == "You cannot act"
                || message == "Silenced"
                || message == "Ability is not ready"
                || message.is_empty() =>
        {
            Ok(retry(sim, actor, hint, 40))
        }
        Err(message) => {
            eprintln!("[combat] monster action rejected for {actor}: {message}");
            Ok(retry(sim, actor, hint, 100))
        }
    }
}

fn stop_movement(sim: &mut Sim, actor: i64) {
    if let Some(actor_mut) = sim.combat.actor_mut(actor)
        && let Some(movement) = actor_mut.movement.as_mut()
    {
        movement.stop_moving(sim.tick as i64);
    }
}

fn chase(sim: &mut Sim, actor: i64, target: Option<i64>) -> Result<Vec<Event>> {
    let Some(target_id) = target else {
        return Ok(retry(sim, actor, None, 40));
    };
    let target_point = sim.combat.actor(target_id).and_then(|actor| actor.point);
    let Some(target_point) = target_point else {
        clear_target(sim, actor);
        return return_home(sim, actor);
    };
    let leash = sim.combat.actor(actor).map_or(0.0, |monster| monster.leash);
    move_to_point(sim, actor, target_point, Some(target_id), leash)
}

fn move_to_point(
    sim: &mut Sim,
    actor: i64,
    point: Point,
    target_hint: Option<i64>,
    limit: f64,
) -> Result<Vec<Event>> {
    let Some((region, from, home, moving_to_point)) = sim.combat.actor(actor).map(|monster| {
        (
            monster.region.clone(),
            monster.point,
            monster.home,
            monster.movement.as_ref().is_some_and(|movement| {
                movement.is_moving()
                    && movement
                        .goal()
                        .is_some_and(|goal| goal.horizontal() == point.horizontal())
            }),
        )
    }) else {
        return Ok(Vec::new());
    };
    if moving_to_point {
        return Ok(vec![think_due(sim, actor, target_hint, 30)]);
    }
    let Some(from) = from else {
        return Ok(retry(sim, actor, target_hint, 40));
    };
    let Some(region) = region else {
        return Ok(retry(sim, actor, target_hint, 40));
    };
    let Some(path) = sim.world.monster_route(&region, from, point) else {
        return Ok(retry(sim, actor, target_hint, 40));
    };
    if let Some(home) = home
        && path
            .iter()
            .any(|waypoint| distance(home, *waypoint) > limit)
    {
        return Ok(retry(sim, actor, target_hint, 40));
    }
    let Some(actor_mut) = sim.combat.actor_mut(actor) else {
        return Ok(Vec::new());
    };
    if actor_mut.movement.is_none() {
        actor_mut.movement = MovementState::new(from, 2).ok();
    }
    let was_moving = actor_mut
        .movement
        .as_ref()
        .is_some_and(|movement| movement.is_moving());
    if let Some(movement) = actor_mut.movement.as_mut() {
        movement.start_moving_along(MovementOwner::MonsterAi, &path, sim.tick as i64);
    }
    let moving = actor_mut
        .movement
        .as_ref()
        .is_some_and(|movement| movement.is_moving());
    if !moving {
        return Ok(retry(sim, actor, target_hint, 40));
    }
    let mut events = vec![think_due(sim, actor, target_hint, 30)];
    if !was_moving {
        events.push(Event::Scheduled {
            at: sim.tick + 1,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterMoveDue { actor })),
        });
    }
    Ok(events)
}
