use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event as RootEvent, MovementEvent};
use crate::game::combat::core::{actions, geometry};
use crate::game::combat::state::action::ActionSource;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    target: i64,
    generation: u64,
) -> Result<Vec<RootEvent>> {
    let Some(actor_ref) = sim.combat.actor(actor).cloned() else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 || actor_ref.target != Some(target) {
        return Ok(Vec::new());
    }
    if actor_ref.target_generation != generation {
        return Ok(Vec::new());
    }
    if actor_ref.action.is_some() || actor_ref.pending_skill.is_some() {
        return Ok(Vec::new());
    }
    if sim.tick < actor_ref.next_attack {
        return Ok(vec![due(actor, target, generation, actor_ref.next_attack)]);
    }
    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    if owner == Some(MovementOwner::Manual) || owner == Some(MovementOwner::Forced) {
        return Ok(vec![due(actor, target, generation, sim.tick + 20)]);
    }
    let key = actor_ref
        .abilities
        .get(&0)
        .cloned()
        .unwrap_or_else(|| "melee_auto_attack".to_string());
    let in_range = sim
        .catalogs
        .combat
        .ability(&key)
        .zip(actor_ref.point)
        .zip(sim.combat.actor(target).and_then(|value| value.point))
        .is_some_and(|((ability, from), to)| {
            if !geometry::in_range_of(
                Some(from),
                Some(to),
                sim.combat
                    .actor(target)
                    .map_or(0.0, |value| value.radius),
                f64::from(ability.trigger_range),
            ) {
                return false;
            }
            actor_ref
                .region
                .as_deref()
                .is_none_or(|region| sim.world.clear(region, from, to))
        });
    let mut events = Vec::new();
    if in_range {
        if owner == Some(MovementOwner::CombatChase)
            || sim
                .world
                .snapshot(actor)
                .is_some_and(|snapshot| snapshot.moving)
        {
            events.push(RootEvent::Movement(MovementEvent::StopRequested {
                id: actor,
                tick: sim.tick as i64,
            }));
        }
    } else if !actor_ref.manual {
        let close = actor_ref
            .point
            .zip(sim.combat.actor(target).and_then(|value| value.point))
            .is_some_and(|(from, to)| geometry::distance(from, to) <= 30.0);
        if close && owner != Some(MovementOwner::CombatChase) {
            if let Some(point) = sim.combat.actor(target).and_then(|value| value.point) {
                events.push(RootEvent::Movement(MovementEvent::ChaseRequested {
                    id: actor,
                    target: point,
                    tick: sim.tick as i64,
                }));
            }
        }
        return Ok(with(events, actor, target, generation, 40));
    }
    match actions::start(sim, actor, ActionSource::AutoAttack, 0, &key, Some(target)) {
        Ok(started) => {
            events.extend(started);
            Ok(events)
        }
        Err(message) if message == "Target out of range" => {
            if !actor_ref.manual {
                let close = actor_ref
                    .point
                    .zip(sim.combat.actor(target).and_then(|value| value.point))
                    .is_some_and(|(from, to)| geometry::distance(from, to) <= 30.0);
                if close && owner != Some(MovementOwner::CombatChase) {
                    if let Some(point) = sim.combat.actor(target).and_then(|value| value.point) {
                        events.push(RootEvent::Movement(MovementEvent::ChaseRequested {
                            id: actor,
                            target: point,
                            tick: sim.tick as i64,
                        }));
                    }
                }
            }
            Ok(with(events, actor, target, generation, 40))
        }
        Err(message) if message == "Action in progress" => {
            Ok(vec![due(actor, target, generation, sim.tick + 1)])
        }
        Err(message) => {
            if !message.is_empty() {
                eprintln!("[combat] auto attack rejected for {actor}: {message}");
            }
            Ok(Vec::new())
        }
    }
}

fn due(actor: i64, target: i64, generation: u64, at: u64) -> RootEvent {
    RootEvent::Scheduled {
        at,
        phase: Phase::Simulation,
        event: Box::new(RootEvent::Combat(CombatEvent::AutoAttackDue {
            actor,
            target,
            generation,
        })),
    }
}

fn with(mut events: Vec<RootEvent>, actor: i64, target: i64, generation: u64, at: u64) -> Vec<RootEvent> {
    events.push(due(actor, target, generation, at));
    events
}
