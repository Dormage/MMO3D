//! Choose and start a monster's next combat action.
//!
//! Target selection and movement belong to `MonsterDecideDue`. This handler
//! maps to the action-selection part of Java's `Battle.turn(Mob)`, which runs
//! on the five-tick battle cadence.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::actions;
use crate::game::combat::monsters::{self, MonsterCtx, MonsterStep};
use crate::game::combat::state::action::ActionSource;
use crate::sim::state::Sim;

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
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if !super::common::battle_active(sim, actor_ref) {
        return Ok(vec![Event::Scheduled {
            at: super::common::next_battle_step(sim),
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
                actor,
                target: target_hint,
            })),
        }]);
    }
    if !sim.tick.is_multiple_of(5) {
        // Java runs monster turns only on Battle.step's five-tick cadence.
        return Ok(retry(sim, actor, target_hint, 5 - sim.tick % 5));
    }
    if let Some(species) = actor_ref.species().map(str::to_string)
        && crate::game::combat::raid::DragonRaid::handles(&species)
    {
        return super::raid::turn(sim, actor);
    }
    let catalog = sim.catalogs.combat.clone();
    if actor_ref.stunned() {
        // Java clears the pending impact when a monster starts its turn
        // stunned. The stun may have been applied after the last turn, so the
        // check must happen here rather than in the effect handler.
        let pending = actor_ref
            .action
            .as_ref()
            .is_some_and(|action| !action.resolved && !action.interrupted);
        let target = actor_ref.target.or(target_hint);
        if pending && let Some(actor) = sim.combat.actor_mut(actor) {
            actor.action = None;
            actor.suspended_action = None;
        }
        return Ok(retry(sim, actor, target, 5));
    }
    if actions::cast_action(actor_ref).is_some() {
        return Ok(Vec::new());
    }
    let target = actor_ref.target.or(target_hint);
    let Some(target_id) = target else {
        return Ok(retry(sim, actor, None, 5));
    };
    let line_of_sight = match sim.combat.actor(target_id) {
        Some(target_ref) => monsters::line_of_sight(&sim.world, actor_ref, target_ref),
        None => true,
    };
    let ctx = MonsterCtx {
        world: &sim.combat,
        navigation: &sim.world,
        catalog: &catalog,
        actor,
        target: Some(target_id),
        now: sim.tick,
        line_of_sight,
        lair_asleep: false,
    };
    let step = actor_ref
        .species()
        .and_then(monsters::get)
        .map(|behavior| behavior.action(&ctx))
        .unwrap_or_else(|| monsters::default_action(&ctx));
    let ready = sim.tick >= actor_ref.next_attack;
    let next_wait = actor_ref
        .next_attack
        .div_ceil(5)
        .saturating_mul(5)
        .saturating_sub(sim.tick)
        .max(5);
    match step {
        MonsterStep::Attack {
            ability_key,
            target,
        } => {
            if !ready {
                return Ok(retry(sim, actor, Some(target), next_wait));
            }
            start(sim, actor, 0, &ability_key, target, Some(target))
        }
        MonsterStep::Skill {
            ability_key,
            target,
        } => {
            if !ready {
                return Ok(retry(sim, actor, target, next_wait));
            }
            start(
                sim,
                actor,
                1,
                &ability_key,
                target.unwrap_or(target_id),
                target,
            )
        }
        MonsterStep::Wait | MonsterStep::Chase | MonsterStep::Target { .. } => {
            Ok(retry(sim, actor, Some(target_id), 5))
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
            Ok(retry(sim, actor, hint, 5))
        }
        Err(message) => {
            eprintln!("[combat] monster action rejected for {actor}: {message}");
            Ok(retry(sim, actor, hint, 100))
        }
    }
}
