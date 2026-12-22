use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::cleanup;
use crate::sim::state::Sim;

/// Java `Battle.cancel` during `tunic_vanish`: clear the selection and any
/// held windup, but keep the instant vanish action alive for its AfterUse.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    Ok(cleanup::cancel_selection(sim, actor))
}
