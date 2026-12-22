use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::game::combat::core::geometry::distance;
use crate::game::services::gathering::MAX_REACH;
use crate::sim::state::Sim;

use super::common;

/// Validate the requested node and begin working it. Java `Gathering.request`
/// has already cancelled any old action by the time this runs.
pub(super) fn handle(sim: &mut Sim, actor: i64, resource: i64) -> Result<Vec<Event>> {
    let Some(region) = sim
        .combat
        .actor(actor)
        .and_then(|actor| actor.region.clone())
    else {
        return Ok(Vec::new());
    };
    let Some(node) = sim.gathering.node(&region, resource).cloned() else {
        message(sim, actor, "Resource depleted");
        return Ok(Vec::new());
    };
    let matches = common::main_hand(sim, actor).is_some_and(|tool| common::matches(&tool, &node));
    if !matches {
        let text = if node.kind == "ore" {
            "Equip a pickaxe"
        } else {
            "Equip a woodcutting axe"
        };
        message(sim, actor, text);
        return Ok(Vec::new());
    }
    if node.worker != 0 {
        message(sim, actor, "Already being gathered");
        return Ok(Vec::new());
    }
    let Some(point) = node.point() else {
        message(sim, actor, "Resource depleted");
        return Ok(Vec::new());
    };
    let Some(snapshot) = sim.world.snapshot(actor) else {
        return Ok(Vec::new());
    };
    let close = common::close(sim, actor, &region, &node);
    if distance(snapshot.position, point) > MAX_REACH
        || (!close && !sim.world.approach_resource(actor, point, sim.tick as i64))
    {
        message(sim, actor, "Resource out of reach");
        return Ok(Vec::new());
    }
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.gathering = Some(resource);
    }
    Ok(actions::stealth_removals(sim, actor))
}

fn message(sim: &mut Sim, actor: i64, text: &str) {
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.message = text.to_string();
    }
}
