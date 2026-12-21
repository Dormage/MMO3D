use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    target: Option<Point>,
    metres: f64,
    heading: (i32, i32),
) -> Result<Vec<Event>> {
    if !sim.world.dash(id, target, metres, heading) {
        return Ok(Vec::new());
    }
    if let Some(snapshot) = sim.world.snapshot(id)
        && let Some(actor) = sim.combat.actor_mut(id)
    {
        actor.point = Some(snapshot.position);
        actor.region = Some(snapshot.region);
    }
    Ok(vec![Event::Combat(CombatEvent::ActorMoved { actor: id })])
}
