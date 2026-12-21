use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, except_slot: Option<u8>) -> Result<Vec<Event>> {
    let Some(actor) = sim.combat.actor_mut(actor) else {
        return Ok(Vec::new());
    };
    let remove: Vec<u64> = actor
        .item_uids
        .iter()
        .filter(|(slot, _)| Some(**slot) != except_slot)
        .map(|(_, uid)| *uid)
        .collect();
    for uid in remove {
        actor.item_cooldowns.remove(&uid);
    }
    Ok(Vec::new())
}
