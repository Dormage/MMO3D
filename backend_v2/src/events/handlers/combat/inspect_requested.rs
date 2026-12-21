use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::{cancel_requested, common};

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
        || actions::cast_action(actor_ref)
            .is_some_and(|action| sim.tick >= action.commit_tick)
    {
        return Ok(Vec::new());
    }
    if target != 0 && !common::inspectable(sim, actor, target) {
        common::message(sim, actor, "Target unavailable");
        return Ok(Vec::new());
    }
    let events = cancel_requested::cancel(sim, actor);
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.inspected = (target != 0).then_some(target);
    }
    Ok(events)
}
