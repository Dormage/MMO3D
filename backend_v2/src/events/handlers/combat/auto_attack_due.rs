use anyhow::Result;

use crate::events::ChestEvent;
use crate::events::event::Event as RootEvent;
use crate::events::handlers::chest::REACH as CHEST_REACH;
use crate::game::combat::core::{actions, effects, time};
use crate::game::models::movement::MovementOwner;
use crate::game::services::population;
use crate::sim::state::Sim;

use super::{cancel_requested, common};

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
    // Unlocking the running action schedules the next swing.
    if actor_ref.action.is_some()
        || actor_ref.suspended_action.is_some()
        || actions::cast_action(&actor_ref).is_some()
        || actor_ref.pending_skill.is_some()
        || actor_ref.gathering.is_some()
    {
        return Ok(Vec::new());
    }
    let now = sim.tick;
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
        sim.world.stop(actor, now as i64);
        return Ok(vec![RootEvent::Chest(ChestEvent::Open {
            hero: actor,
            chest: target,
        })]);
    }
    if !chest && !sim.combat.hostile(actor, target) {
        return Ok(cancel_requested::cancel(sim, actor));
    }
    let in_range = !chest
        && catalog.ability(&key).is_some_and(|ability| {
            actions::target_in_range(sim, actor, target, f64::from(ability.trigger_range))
        });

    let chasing = owner == Some(MovementOwner::CombatChase);
    if in_range && now < actor_ref.next_attack {
        // Come a little closer than needed while the weapon recovers, so a
        // walking target does not make the hero stop and start all the time.
        let settled = catalog.ability(&key).is_some_and(|ability| {
            let reach = f64::from(ability.trigger_range) - 1.0;
            actions::target_in_range(sim, actor, target, reach.max(1.0))
        });
        if !chasing || settled {
            if chasing {
                sim.world.stop(actor, now as i64);
            }
            return Ok(schedule(sim, actor, now + 5));
        }
    } else if in_range {
        let snapshot = sim.world.snapshot(actor);
        if snapshot.as_ref().is_some_and(|value| value.moving) || chasing {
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
    if common::follow(sim, actor, target) {
        return Ok(schedule(sim, actor, now + 5));
    }
    let events = cancel_requested::cancel(sim, actor);
    common::message(sim, actor, "No clear approach");
    Ok(events)
}

fn schedule(sim: &Sim, actor: i64, earliest: u64) -> Vec<RootEvent> {
    actions::schedule_auto_attack(sim, actor, earliest)
        .into_iter()
        .collect()
}
