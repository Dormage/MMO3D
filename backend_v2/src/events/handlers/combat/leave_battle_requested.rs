use anyhow::Result;

use crate::events::{DuelOutcome, Event};
use crate::game::combat::core::effects;
use crate::sim::state::Sim;

use super::{cancel_requested, duel_end};

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim.combat.actor(actor).is_none() {
        return Ok(Vec::new());
    }
    let mut events = duel_end::end(sim, actor, DuelOutcome::Ended);
    events.extend(cancel_requested::cancel(sim, actor));
    let catalog = sim.catalogs.combat.clone();
    effects::clear_effects(&mut sim.combat, &catalog, actor);
    Ok(events)
}
