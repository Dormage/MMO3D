//! Choose a monster's target and movement.
//!
//! Java runs this logic in `MonsterPopulation.decide`, on a thirty-tick
//! cadence. Combat actions run separately in `MonsterThinkDue`.

use anyhow::Result;

use crate::content::combat::CombatCatalog;
use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::geometry::distance;
use crate::game::combat::core::{cleanup, effects};
use crate::game::combat::monsters::{self, MonsterCtx, MonsterStep};
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::models::movement::{MovementOwner, MovementState};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

const HOME_EPSILON: f64 = 0.5;
const WANDER_PERIOD: u64 = 100;
const DECISION_PERIOD: u64 = 30;
// Allow a moving target to cross a temporarily unroutable surface.
const CHASE_GRACE: u64 = 7 * DECISION_PERIOD;

fn scheduled(sim: &Sim, actor: i64, delay: u64) -> Event {
    Event::Scheduled {
        at: sim.tick + delay,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterDecideDue { actor })),
    }
}

fn schedule_decision(sim: &mut Sim, actor: i64, delay: u64) -> Vec<Event> {
    vec![wake(sim, actor, delay)]
}

pub(super) fn wake(sim: &mut Sim, actor: i64, delay: u64) -> Event {
    set_decision_due(sim, actor, sim.tick + delay);
    scheduled(sim, actor, delay)
}

fn timer_due(sim: &Sim, actor: i64, name: &str) -> Option<u64> {
    sim.combat.actor(actor).and_then(|monster| {
        monster.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == name => Some(*due_tick),
            _ => None,
        })
    })
}

fn set_decision_due(sim: &mut Sim, actor: i64, due: u64) {
    let Some(monster) = sim.combat.actor_mut(actor) else {
        return;
    };
    if let Some(memory) = monster.memory.iter_mut().find(|memory| {
        matches!(
            memory,
            MonsterMemory::Timer { key, .. } if key == "decision"
        )
    }) {
        *memory = MonsterMemory::Timer {
            key: "decision".to_string(),
            due_tick: due,
        };
    } else {
        monster.memory.push(MonsterMemory::Timer {
            key: "decision".to_string(),
            due_tick: due,
        });
    }
}

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let due = timer_due(sim, actor, "decision").unwrap_or(sim.tick);
    if sim.tick < due {
        return Ok(Vec::new());
    }
    let (dead, forced, target, hold_until) = {
        let Some(actor_ref) = sim.combat.actor(actor) else {
            return Ok(Vec::new());
        };
        let hold = actor_ref.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == "hold" => Some(*due_tick),
            _ => None,
        });
        (
            actor_ref.dead || actor_ref.hp <= 0,
            actor_ref
                .movement
                .as_ref()
                .is_some_and(|movement| movement.owner() == MovementOwner::Forced),
            actor_ref.target,
            hold,
        )
    };
    if dead {
        return Ok(Vec::new());
    }
    if forced {
        // Java's forced branch skips decision and hold checks. Keep polling
        // until the knockback finishes before choosing a new route.
        return Ok(vec![scheduled(sim, actor, 1)]);
    }
    let catalog = sim.catalogs.combat.clone();
    if let Some(until) = hold_until
        && sim.tick < until
    {
        return Ok(schedule_decision(sim, actor, until - sim.tick));
    }
    set_decision_due(sim, actor, sim.tick + DECISION_PERIOD);
    let species = sim
        .combat
        .actor(actor)
        .and_then(|actor| actor.species().map(str::to_string));
    let lair_asleep = species
        .as_deref()
        .is_some_and(crate::game::combat::raid::DragonRaid::handles)
        && sim
            .combat
            .actor(actor)
            .and_then(|actor| actor.region.as_deref())
            == Some("dragon_lair")
        && !sim.monsters.awakened("dragon_lair");
    let mut target = target;
    let mut events = Vec::new();
    if lair_asleep && target.is_some() {
        events.extend(disengage(sim, actor));
        target = None;
    }
    if let Some(target_id) = target {
        let lost = sim
            .combat
            .actor(target_id)
            .is_none_or(|target| target.dead || target.hp <= 0)
            || !sim.combat.hostile(actor, target_id)
            || outside_leash(sim, actor, target_id);
        if lost {
            match next_target(sim, actor, &catalog, lair_asleep)
                .filter(|candidate| *candidate != target_id)
            {
                Some(replacement) => {
                    clear_chase_retry(sim, actor);
                    adopt_target(sim, actor, replacement);
                    target = Some(replacement);
                }
                None => {
                    events.extend(disengage(sim, actor));
                    target = None;
                }
            }
        } else {
            adopt_target(sim, actor, target_id);
        }
    }
    if target.is_none()
        && sim
            .combat
            .actor(actor)
            .is_some_and(|monster| monster.returning())
    {
        events.extend(return_home(sim, actor)?);
        return Ok(events);
    }
    let actor_ref = match sim.combat.actor(actor) {
        Some(actor_ref) => actor_ref,
        None => return Ok(events),
    };
    let line_of_sight = match target.and_then(|target| sim.combat.actor(target)) {
        Some(target_ref) => monsters::line_of_sight(&sim.world, actor_ref, target_ref),
        None => true,
    };
    let ctx = MonsterCtx {
        world: &sim.combat,
        navigation: &sim.world,
        catalog: &catalog,
        actor,
        target,
        now: sim.tick,
        line_of_sight,
        lair_asleep,
    };
    let step = actor_ref
        .species()
        .and_then(monsters::get)
        .map(|behavior| behavior.decide(&ctx))
        .unwrap_or_else(|| monsters::default_decide(&ctx));
    match step {
        MonsterStep::Wait => {
            if target.is_none() {
                if actor_moving(sim, actor) {
                    events.extend(schedule_decision(sim, actor, DECISION_PERIOD));
                    return Ok(events);
                }
                events.extend(idle(sim, actor)?);
                return Ok(events);
            }
            clear_chase_retry(sim, actor);
            stop_movement(sim, actor);
            events.extend(schedule_decision(sim, actor, DECISION_PERIOD));
            Ok(events)
        }
        MonsterStep::Chase => {
            events.extend(chase(sim, actor, target)?);
            Ok(events)
        }
        MonsterStep::Target { target } => {
            if sim
                .combat
                .actor(actor)
                .is_some_and(|monster| monster.target.is_none())
            {
                adopt_target(sim, actor, target);
            }
            events.extend(schedule_decision(sim, actor, 0));
            Ok(events)
        }
        MonsterStep::Attack { .. } | MonsterStep::Skill { .. } => {
            // Action selection belongs to MonsterThinkDue. If a species
            // override still returns an action here, treat it as holding the
            // current position until the next action turn.
            stop_movement(sim, actor);
            events.extend(schedule_decision(sim, actor, DECISION_PERIOD));
            Ok(events)
        }
    }
}

fn clear_chase_retry(sim: &mut Sim, actor: i64) {
    if let Some(monster) = sim.combat.actor_mut(actor) {
        monster.memory.retain(
            |entry| !matches!(entry, MonsterMemory::Timer { key, .. } if key == "chase_retry"),
        );
    }
}

fn adopt_target(sim: &mut Sim, actor: i64, target: i64) {
    if let Some(monster) = sim.combat.actor_mut(actor) {
        if monster.target != Some(target) {
            monster.target = Some(target);
            monster.target_generation = monster.target_generation.saturating_add(1);
        }
        monster.set_returning(false);
        monster.set_recovering(false);
    }
}

fn next_target(sim: &Sim, actor: i64, catalog: &CombatCatalog, lair_asleep: bool) -> Option<i64> {
    if sim.combat.actor(actor).is_none() {
        return None;
    }
    let ctx = MonsterCtx {
        world: &sim.combat,
        navigation: &sim.world,
        catalog,
        actor,
        target: None,
        now: sim.tick,
        line_of_sight: true,
        lair_asleep,
    };
    ctx.nearest_hostile()
}

/// End the fight when no replacement target exists. Cancel the pending action,
/// remove every active effect, stop moving, and start fast regeneration until
/// the monster is full again.
fn disengage(sim: &mut Sim, actor: i64) -> Vec<Event> {
    let catalog = sim.catalogs.combat.clone();
    let casting = sim
        .combat
        .actor(actor)
        .is_some_and(|monster| monster.action.is_some());
    let mut events = cleanup::cancel(sim, actor);
    // Cancelling a windup also removes the unlock that schedules the next turn.
    if casting {
        events.push(crate::events::schedule_monster_think(
            sim,
            actor,
            sim.tick + 1,
            None,
        ));
    }
    clear_chase_retry(sim, actor);
    stop_movement(sim, actor);
    events.extend(effects::clear_effects(&mut sim.combat, &catalog, actor));
    if sim
        .combat
        .actor(actor)
        .and_then(|monster| monster.species())
        .is_some_and(crate::game::combat::raid::DragonRaid::handles)
    {
        sim.combat.raid.casts.remove(&actor);
        sim.combat.raid.casts_counted.remove(&actor);
    }
    if let Some(monster) = sim.combat.actor_mut(actor) {
        monster.set_retaliating(false);
        monster.set_returning(true);
        monster.set_recovering(true);
        super::monster_turn::calm(monster);
        super::monster_turn::set_timer(monster, "hold", 0);
        super::monster_turn::set_regen_timer(monster, sim.tick);
    }
    events
}

fn outside_leash(sim: &Sim, actor: i64, target: i64) -> bool {
    let Some(monster) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_point) = sim
        .combat
        .actor(target)
        .and_then(|target| monsters::live_position(&sim.world, target))
    else {
        return false;
    };
    let species = monster.species();
    if monster
        .region
        .as_deref()
        .is_some_and(|region| sim.world.monster_forbidden(region, species, target_point))
    {
        return true;
    }
    let Some(home) = monster.home else {
        return false;
    };
    distance(home, target_point) > monster.leash * 2.0
}

fn return_home(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(monster) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let Some(home) = monster.home else {
        if let Some(monster) = sim.combat.actor_mut(actor) {
            monster.set_returning(false);
        }
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    let Some(point) = monster.point else {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    if distance(point, home) <= HOME_EPSILON {
        if let Some(monster) = sim.combat.actor_mut(actor) {
            monster.set_returning(false);
        }
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    }
    let leash = monster.leash * 2.0;
    move_to_point(sim, actor, home, leash)
}

fn idle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(monster) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let Some(home) = monster.home else {
        stop_movement(sim, actor);
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    let Some(point) = monster.point else {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    let wander = monster.wander;
    if wander <= 0.0 {
        stop_movement(sim, actor);
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    }
    let due = match wander_due(sim, actor) {
        Some(due) => due,
        None => {
            let due = sim.tick + 50 + (actor.unsigned_abs() % 250);
            set_wander_due(sim, actor, due);
            stop_movement(sim, actor);
            return Ok(schedule_decision(sim, actor, due - sim.tick));
        }
    };
    if sim.tick < due {
        return Ok(schedule_decision(sim, actor, due - sim.tick));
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
        let events = move_to_point(sim, actor, candidate, wander)?;
        if actor_moving(sim, actor) {
            return Ok(events);
        }
    }
    Ok(schedule_decision(sim, actor, WANDER_PERIOD))
}

fn wander_due(sim: &Sim, actor: i64) -> Option<u64> {
    sim.combat.actor(actor).and_then(|monster| {
        monster.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == "wander" => Some(*due_tick),
            _ => None,
        })
    })
}

pub(super) fn set_wander_due(sim: &mut Sim, actor: i64, due: u64) {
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

fn stop_movement(sim: &mut Sim, actor: i64) {
    if let Some(actor_mut) = sim.combat.actor_mut(actor)
        && let Some(movement) = actor_mut.movement.as_mut()
    {
        movement.stop_moving(sim.tick as i64);
    }
}

fn chase(sim: &mut Sim, actor: i64, target: Option<i64>) -> Result<Vec<Event>> {
    let Some(target_id) = target else {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    let target_point = sim
        .combat
        .actor(target_id)
        .and_then(|target| monsters::live_position(&sim.world, target));
    let Some(target_point) = target_point else {
        let mut events = disengage(sim, actor);
        events.extend(return_home(sim, actor)?);
        return Ok(events);
    };
    let leash = sim
        .combat
        .actor(actor)
        .map_or(0.0, |monster| monster.leash * 2.0);
    let events = move_to_point(sim, actor, target_point, leash)?;
    if actor_moving(sim, actor) {
        clear_chase_retry(sim, actor);
        return Ok(events);
    }

    // Only failed routes get a grace period. Dead, forbidden and out-of-leash
    // targets have already been handled before this decision.
    match timer_due(sim, actor, "chase_retry") {
        None => {
            if let Some(monster) = sim.combat.actor_mut(actor) {
                super::monster_turn::set_timer(monster, "chase_retry", sim.tick + CHASE_GRACE);
            }
            Ok(events)
        }
        Some(deadline) if sim.tick < deadline => Ok(events),
        Some(_) => {
            let mut reset = disengage(sim, actor);
            reset.extend(return_home(sim, actor)?);
            Ok(reset)
        }
    }
}

fn move_to_point(sim: &mut Sim, actor: i64, point: Point, limit: f64) -> Result<Vec<Event>> {
    let Some((region, species, from, home, moving_to_point)) =
        sim.combat.actor(actor).map(|monster| {
            (
                monster.region.clone(),
                monster.species().map(str::to_string),
                monster
                    .movement
                    .as_ref()
                    .map(|movement| movement.anchor())
                    .or(monster.point),
                monster.home,
                monster.movement.as_ref().is_some_and(|movement| {
                    movement.is_moving()
                        && movement
                            .goal()
                            .is_some_and(|goal| goal.horizontal() == point.horizontal())
                }),
            )
        })
    else {
        return Ok(Vec::new());
    };
    if moving_to_point {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    }
    let Some(from) = from else {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    let Some(region) = region else {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    let Some(path) = sim
        .world
        .monster_route_for(&region, species.as_deref(), from, point)
    else {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    };
    if let Some(home) = home
        && path
            .iter()
            .any(|waypoint| distance(home, *waypoint) > limit)
    {
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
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
        return Ok(schedule_decision(sim, actor, DECISION_PERIOD));
    }
    let mut events = Vec::new();
    if !was_moving {
        events.push(Event::Scheduled {
            at: sim.tick + 1,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterMoveDue { actor })),
        });
    }
    events.extend(schedule_decision(sim, actor, DECISION_PERIOD));
    Ok(events)
}
