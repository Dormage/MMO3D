use anyhow::Result;

use crate::events::AbilityAction;
use crate::events::Event;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(sim: &mut Sim, action: AbilityAction) -> Result<Vec<Event>> {
    common::handle(sim, action, "auto_attack_recurve_bow_t3")
}
