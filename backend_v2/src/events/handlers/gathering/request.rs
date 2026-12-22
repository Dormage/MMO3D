use anyhow::Result;

use crate::events::Event;
use crate::events::handlers::combat;
use crate::game::combat::core::actions;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

/// Java `Gathering.request`: cancel first, then validate and begin the node.
/// The cancel stops combat pursuit synchronously so validation and approach
/// see the same movement owner as the Java command.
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
    events.extend(super::begin::handle(sim, actor, resource)?);
    Ok(events)
}
