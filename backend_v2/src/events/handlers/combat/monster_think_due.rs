use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::actions;
use crate::game::combat::monsters::{self, MonsterCtx, MonsterStep};
use crate::game::combat::state::action::ActionSource;
use crate::game::models::movement::{MovementOwner, MovementState};
use crate::sim::state::Sim;

fn retry(sim: &Sim, actor: i64, target: Option<i64>, delay: u64) -> Vec<Event> {
    vec![Event::Scheduled {
        at: sim.tick + delay,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
            actor,
            target,
        })),
    }]
}

pub(super) fn handle(sim: &mut Sim, actor: i64, target_hint: Option<i64>) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 || actor_ref.action.is_some() {
        return Ok(Vec::new());
    }
    let target = actor_ref.target.or(target_hint);
    if let Some(target) = target {
        if !sim.combat.hostile(actor, target) {
            if let Some(actor_mut) = sim.combat.actor_mut(actor) {
                actor_mut.target = None;
            }
            return Ok(retry(sim, actor, None, 40));
        }
        if actor_ref.target != Some(target)
            && let Some(actor_mut) = sim.combat.actor_mut(actor)
        {
            actor_mut.target = Some(target);
        }
    }
    let actor_ref = match sim.combat.actor(actor) {
        Some(actor_ref) => actor_ref,
        None => return Ok(Vec::new()),
    };
    let catalog = sim.catalogs.combat.clone();
    if actor_ref.controlled(&catalog) {
        return Ok(retry(sim, actor, target, 40));
    }
    let ctx = MonsterCtx {
        world: &sim.combat,
        catalog: &catalog,
        actor,
        target,
        now: sim.tick,
    };
    let step = actor_ref
        .species()
        .and_then(monsters::get)
        .map(|behavior| behavior.think(&ctx))
        .unwrap_or_else(|| monsters::default_step(&ctx));
    let ready = sim.tick >= actor_ref.next_attack;
    match step {
        MonsterStep::Wait => {
            stop_movement(sim, actor);
            Ok(retry(sim, actor, target, 40))
        }
        MonsterStep::Chase => chase(sim, actor, target),
        MonsterStep::Target { target } => {
            if let Some(actor_mut) = sim.combat.actor_mut(actor)
                && actor_mut.target.is_none()
            {
                actor_mut.target = Some(target);
                actor_mut.target_generation += 1;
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
        stop_movement(sim, actor);
        return Ok(retry(sim, actor, None, 40));
    };
    let target_point = sim.combat.actor(target_id).and_then(|actor| actor.point);
    let Some(target_point) = target_point else {
        stop_movement(sim, actor);
        return Ok(retry(sim, actor, None, 40));
    };
    let Some((region, from, moving_to_target)) = sim.combat.actor(actor).map(|actor| {
        (
            actor.region.clone(),
            actor.point,
            actor.movement.as_ref().is_some_and(|movement| {
                movement.is_moving() && movement.goal() == Some(target_point)
            }),
        )
    }) else {
        return Ok(Vec::new());
    };
    let Some(from) = from else {
        stop_movement(sim, actor);
        return Ok(retry(sim, actor, Some(target_id), 40));
    };
    if moving_to_target {
        return Ok(vec![think_due(sim, actor, Some(target_id), 30)]);
    }
    let Some(region) = region else {
        return Ok(retry(sim, actor, Some(target_id), 40));
    };
    let Some(path) = sim.world.monster_route(&region, from, target_point) else {
        return Ok(retry(sim, actor, Some(target_id), 40));
    };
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
        return Ok(retry(sim, actor, Some(target_id), 40));
    }
    let mut events = vec![think_due(sim, actor, Some(target_id), 30)];
    if !was_moving {
        events.push(Event::Scheduled {
            at: sim.tick + 1,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterMoveDue { actor })),
        });
    }
    Ok(events)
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
