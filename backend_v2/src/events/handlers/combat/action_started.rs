use anyhow::Result;

use crate::events::{Event, presentation};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let Some(action) = actor_ref
        .action
        .as_ref()
        .filter(|action| action.id == action_id)
        .cloned()
    else {
        return Ok(Vec::new());
    };
    let monster = actor_ref.is_monster();
    let species = actor_ref.species().map(str::to_string);
    let nova = actor_ref.nova_active();
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.engaged_until = action.end_tick.max(actor_ref.engaged_until);
    }
    let target = action.target.unwrap_or(0);
    if monster {
        let delay = action
            .commit_tick
            .saturating_sub(action.started_tick) as i64;
        let definition = species
            .as_deref()
            .and_then(|species| sim.catalogs.combat.monster(species));
        let key = crate::game::combat::monsters::cast_key(
            species.as_deref().unwrap_or_default(),
            definition,
            &action.ability_key,
            action.slot,
            nova,
        );
        presentation::push(sim, Some(actor), "swing", actor, target, &key, delay);
    } else {
        let duration = action.end_tick.saturating_sub(action.started_tick) as i64;
        presentation::push(
            sim,
            Some(actor),
            "cast",
            actor,
            target,
            &action.ability_key,
            duration,
        );
    }
    Ok(Vec::new())
}
