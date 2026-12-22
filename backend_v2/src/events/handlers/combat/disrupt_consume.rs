use anyhow::Result;

use crate::content::combat::ConsumeTrigger;
use crate::events::Event;
use crate::game::combat::core::effects;
use crate::sim::state::Sim;

/// Java `Unit.consumeDisrupt`: one stack leaves every disruption mark.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim.combat.actor(actor).is_none() {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    Ok(effects::consume(
        &mut sim.combat,
        &catalog,
        actor,
        ConsumeTrigger::OnSkillCast,
    ))
}
