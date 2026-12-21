use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, id: i64, target: Point, tick: i64) -> Result<Vec<Event>> {
    if sim.world.chase(id, target, tick) {
        return Ok(vec![Event::Movement(MovementEvent::MoveStarted {
            id,
            owner: MovementOwner::CombatChase,
        })]);
    }
    if let Some(actor) = sim.combat.actor_mut(id) {
        actor.target = None;
        actor.pending_skill = None;
        actor.target_generation = actor.target_generation.saturating_add(1);
        actor.message = "No clear approach".to_string();
    }
    Ok(vec![Event::Movement(MovementEvent::MoveRejected { id })])
}
