use anyhow::Result;

use crate::events::{CombatEvent, Event, MovementEvent};
use crate::game::combat::core::actions;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    _conn: Option<crate::ids::ConnId>,
    _sequence: u16,
    actor: i64,
    target: i64,
    action_id: Option<u64>,
) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if action_id.is_some_and(|id| {
        actor_ref
            .action
            .as_ref()
            .is_some_and(|action| action.id != id)
    }) {
        return Ok(Vec::new());
    }
    if actor_ref
        .action
        .as_ref()
        .is_some_and(|action| sim.tick >= action.commit_tick)
    {
        return Ok(Vec::new());
    }
    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    if owner == Some(MovementOwner::Forced) {
        return Ok(Vec::new());
    }
    if target == 0 {
        let mut events = stop_chase(owner, actor, sim.tick);
        if let Some(action) = actor_ref.action.clone() {
            events.push(Event::Combat(CombatEvent::ActionCancelled {
                actor,
                action_id: action.id,
            }));
        }
        if let Some(actor_ref) = sim.combat.actor_mut(actor) {
            actor_ref.target = None;
            actor_ref.inspected = None;
            actor_ref.pending_skill = None;
            actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
        }
        return Ok(events);
    }
    if target == actor {
        return Ok(Vec::new());
    }
    if !common::inspectable(sim, actor, target) {
        common::message(sim, actor, "Target unavailable");
        return Ok(Vec::new());
    }
    let hostile = sim.combat.hostile(actor, target);
    let target_is_hero = sim.combat.actor(target).is_some_and(|value| value.is_hero());
    if target_is_hero && !hostile {
        let region = sim
            .combat
            .actor(actor)
            .and_then(|value| value.region.clone())
            .unwrap_or_default();
        let open_pvp = region == "graveyard" || region == "arena";
        let text = if open_pvp {
            "Player unavailable during a duel"
        } else {
            "Safe zone: press J to challenge this player"
        };
        common::message(sim, actor, text);
        return Ok(Vec::new());
    }
    if actor_ref.action.is_some() || actor_ref.controlled(&sim.catalogs.combat) {
        return Ok(Vec::new());
    }
    let same = actor_ref.target == Some(target);
    if same && !actor_ref.manual && actor_ref.pending_skill.is_none() {
        return Ok(Vec::new());
    }
    let mut events = stop_chase(owner, actor, sim.tick);
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.target = Some(target);
        actor_ref.inspected = None;
        actor_ref.pending_skill = None;
        actor_ref.manual = false;
        if !same {
            actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
        }
    }
    if let Some(event) = actions::schedule_auto_attack(sim, actor, sim.tick) {
        events.push(event);
    }
    Ok(events)
}

fn stop_chase(owner: Option<MovementOwner>, actor: i64, tick: u64) -> Vec<Event> {
    if owner == Some(MovementOwner::CombatChase) {
        vec![Event::Movement(MovementEvent::StopRequested {
            id: actor,
            tick: tick as i64,
        })]
    } else {
        Vec::new()
    }
}
