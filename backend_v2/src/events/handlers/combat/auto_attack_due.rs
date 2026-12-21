use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::actions;
use crate::game::combat::state::action::ActionSource;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    target: i64,
    generation: u64,
) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 || actor_ref.target != Some(target) {
        return Ok(Vec::new());
    }
    if actor_ref.target_generation != generation {
        return Ok(Vec::new());
    }
    if actor_ref.action.is_some() {
        return Ok(Vec::new());
    }
    if sim.tick < actor_ref.next_attack {
        return Ok(vec![Event::Scheduled {
            at: actor_ref.next_attack,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::AutoAttackDue {
                actor,
                target,
                generation,
            })),
        }]);
    }
    let key = actor_ref
        .abilities
        .get(&0)
        .cloned()
        .unwrap_or_else(|| "melee_auto_attack".to_string());
    match actions::start(sim, actor, ActionSource::AutoAttack, 0, &key, Some(target)) {
        Ok(events) => Ok(events),
        Err(message) if message == "Target out of range" => Ok(vec![Event::Scheduled {
            at: sim.tick + 40,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::AutoAttackDue {
                actor,
                target,
                generation,
            })),
        }]),
        Err(message) if message == "Action in progress" => Ok(vec![Event::Scheduled {
            at: sim.tick + 1,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::AutoAttackDue {
                actor,
                target,
                generation,
            })),
        }]),
        Err(message) => {
            if !message.is_empty() {
                eprintln!("[combat] auto attack rejected for {actor}: {message}");
            }
            Ok(Vec::new())
        }
    }
}
