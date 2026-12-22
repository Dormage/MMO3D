use anyhow::Result;

use crate::events::handlers::combat;
use crate::events::{Event, GatheringEvent};
use crate::game::combat::core::actions;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

/// Java `Gathering.request` up to `battle.cancel(h)`. Node validation is a
/// separate follow-up so the movement stop produced by the cancel runs first.
pub(super) fn handle(sim: &mut Sim, actor: i64, resource: i64) -> Result<Vec<Event>> {
    let Some(snapshot) = sim.world.snapshot(actor) else {
        return Ok(Vec::new());
    };
    let skip = {
        let Some(actor_ref) = sim.combat.actor(actor) else {
            return Ok(Vec::new());
        };
        actor_ref.hp <= 0
            || actor_ref.controlled(&sim.catalogs.combat)
            || actor_ref.rooted(&sim.catalogs.combat)
            || actions::cast_action(actor_ref).is_some()
            || actor_ref.duel_start.is_some()
            || snapshot.owner == MovementOwner::Forced
            || actor_ref.gathering == Some(resource)
    };
    if skip {
        return Ok(Vec::new());
    }
    let mut events = combat::cancel_actor(sim, actor);
    if resource == 0 {
        return Ok(events);
    }
    events.push(Event::Gathering(GatheringEvent::Begin { actor, resource }));
    Ok(events)
}
