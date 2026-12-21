use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, except_slot: Option<u8>) -> Result<Vec<Event>> {
    let Some(actor) = sim.combat.actor_mut(actor) else {
        return Ok(Vec::new());
    };
    let except = except_slot.and_then(|slot| actor.abilities.get(&slot).cloned());
    actor
        .cooldowns
        .retain(|key, _| except.as_deref() != Some(key.as_str()));
    Ok(Vec::new())
}
