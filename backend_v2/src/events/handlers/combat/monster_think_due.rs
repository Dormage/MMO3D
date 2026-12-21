use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::actions;
use crate::game::combat::monsters::{self, MonsterCtx, MonsterStep};
use crate::game::combat::state::action::ActionSource;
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
    if sim.tick < actor_ref.next_attack {
        let at = actor_ref.next_attack;
        return Ok(vec![Event::Scheduled {
            at,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
                actor,
                target: target_hint,
            })),
        }]);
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
    match step {
        MonsterStep::Wait | MonsterStep::Chase => Ok(retry(sim, actor, target, 40)),
        MonsterStep::Attack {
            ability_key,
            target,
        } => start(sim, actor, 0, &ability_key, target, target_hint),
        MonsterStep::Skill {
            ability_key,
            target,
        } => start(
            sim,
            actor,
            1,
            &ability_key,
            target.unwrap_or_default(),
            target_hint,
        ),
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
