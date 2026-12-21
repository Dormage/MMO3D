use anyhow::Result;

use crate::events::{CombatEvent, Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    _conn: Option<ConnId>,
    _sequence: u16,
    actor: i64,
    target: i64,
) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead
        || actor_ref.hp <= 0
        || actor_ref
            .action
            .as_ref()
            .is_some_and(|action| sim.tick >= action.commit_tick)
    {
        return Ok(Vec::new());
    }
    if target != 0 && !common::inspectable(sim, actor, target) {
        common::message(sim, actor, "Target unavailable");
        return Ok(Vec::new());
    }
    let owner = sim
        .world
        .snapshot(actor)
        .map(|snapshot| snapshot.owner);
    let mut events = Vec::new();
    if owner == Some(MovementOwner::CombatChase) {
        events.push(Event::Movement(MovementEvent::StopRequested {
            id: actor,
            tick: sim.tick as i64,
        }));
    }
    if let Some(action) = actor_ref.action.clone() {
        events.push(Event::Combat(CombatEvent::ActionCancelled {
            actor,
            action_id: action.id,
        }));
    }
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        if target == 0 {
            actor_ref.inspected = None;
            actor_ref.target = None;
            actor_ref.pending_skill = None;
        } else {
            actor_ref.inspected = Some(target);
            actor_ref.target = None;
            actor_ref.pending_skill = None;
        }
    }
    Ok(events)
}
