use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::Event as RootEvent;
use crate::game::combat::core::{actions, effects, time};
use crate::game::models::movement::MovementOwner;
use crate::game::services::population;
use crate::sim::state::Sim;

use super::{cancel_requested, common};

/// Metres between a hero and the edge of a chest when it opens. The client uses
/// the same reach in scripts/treasure_chest.gd.
const CHEST_REACH: f64 = 1.4;

/// Java's basic attack branch, moved out of the five tick hero turn. The
/// handler validates the target before control checks, follows a chase request
/// when out of range, and only starts the basic attack once in range.
pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    target: i64,
    generation: u64,
) -> Result<Vec<RootEvent>> {
    let Some(actor_ref) = sim.combat.actor(actor).cloned() else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 || actor_ref.frozen {
        return Ok(Vec::new());
    }
    if !sim.tick.is_multiple_of(5) {
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            actor,
            time::step_ceiling(sim.tick),
            crate::events::event::Phase::Simulation,
            RootEvent::Combat(crate::events::CombatEvent::AutoAttackDue {
                actor,
                target,
                generation,
            }),
        )]);
    }
    if actor_ref.target != Some(target) {
        return Ok(Vec::new());
    }
    if actor_ref.target_generation != generation {
        return Ok(Vec::new());
    }
    if actor_ref.is_hero() && sim.tick < actor_ref.duel_ready {
        return Ok(schedule(sim, actor, sim.tick + 5));
    }
    if !common::target_available(sim, actor, target) {
        return Ok(cancel_requested::cancel(sim, actor));
    }
    // A replacement action consumes the previous request. Only an explicit
    // attack schedules a new swing after an unlock.
    if actor_ref.action.is_some()
        || actor_ref.suspended_action.is_some()
        || actions::cast_action(&actor_ref).is_some()
        || actor_ref.pending_skill.is_some()
    {
        return Ok(Vec::new());
    }
    let now = sim.tick;
    if now < actor_ref.next_attack {
        return Ok(schedule(sim, actor, now + 5));
    }
    if actor_ref.controlled(&sim.catalogs.combat) {
        return Ok(schedule(sim, actor, now + 5));
    }

    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    if owner == Some(MovementOwner::Manual) || owner == Some(MovementOwner::Forced) {
        return Ok(schedule(sim, actor, now + 5));
    }

    let catalog = sim.catalogs.combat.clone();
    let key = actor_ref
        .abilities
        .get(&0)
        .cloned()
        .unwrap_or_else(|| "melee_auto_attack".to_string());
    let chest = sim
        .combat
        .actor(target)
        .and_then(|value| value.species())
        .is_some_and(population::is_chest);
    if chest && actions::target_in_range(sim, actor, target, CHEST_REACH) {
        // Opening a chest is its death: the population schedules the next one
        // and the opener receives the loot, as with any other monster.
        sim.world.stop(actor, now as i64);
        return Ok(vec![RootEvent::Combat(CombatEvent::Defeated {
            actor: target,
            killer: Some(actor),
            from_effect: false,
        })]);
    }
    let in_range = !chest && catalog.ability(&key).is_some_and(|ability| {
        actions::target_in_range(sim, actor, target, f64::from(ability.trigger_range))
    });

    if in_range {
        let snapshot = sim.world.snapshot(actor);
        if snapshot.as_ref().is_some_and(|value| value.moving)
            || owner == Some(MovementOwner::CombatChase)
        {
            // Java stops before `use`, even when the basic attack is then
            // rejected by its cooldown or controller gates.
            sim.world.stop(actor, now as i64);
        }
        match actions::start(
            sim,
            actor,
            crate::game::combat::state::action::ActionSource::AutoAttack,
            0,
            &key,
            Some(target),
        ) {
            Ok(started) => {
                let mut events = effects::consume_action_start(&mut sim.combat, &catalog, actor);
                // Java `use` stops once its preflight gates pass, clearing a
                // stale MANUAL owner even when the hero was already idle.
                sim.world.stop(actor, now as i64);
                events.extend(started);
                return Ok(events);
            }
            Err(message) => {
                if !message.is_empty() {
                    eprintln!("[combat] auto attack rejected for {actor}: {message}");
                }
                return Ok(schedule(sim, actor, now + 5));
            }
        }
    }

    if actor_ref.manual {
        return Ok(schedule(sim, actor, now + 5));
    }
    if actor_ref.rooted(&catalog) {
        return Ok(schedule(sim, actor, now + 5));
    }
    if now < actor_ref.route {
        return Ok(schedule(sim, actor, now + 5));
    }
    if let Some(anchor) = actions::target_anchor(sim, target) {
        if let Some(actor_ref) = sim.combat.actor_mut(actor) {
            actor_ref.route = now + 40;
        }
        if sim.world.chase(actor, anchor, now as i64) {
            return Ok(schedule(sim, actor, now + 5));
        }
    }
    let mut events = cancel_requested::cancel(sim, actor);
    common::message(sim, actor, "No clear approach");
    events.extend(schedule(sim, actor, now + 5));
    Ok(events)
}

fn schedule(sim: &Sim, actor: i64, earliest: u64) -> Vec<RootEvent> {
    actions::schedule_auto_attack(sim, actor, earliest)
        .into_iter()
        .collect()
}
