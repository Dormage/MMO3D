use anyhow::Result;

use crate::events::AbilityAction;
use crate::events::Event;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(sim: &mut Sim, action: AbilityAction) -> Result<Vec<Event>> {
    common::handle(sim, action, "black_dragon_brood_thunder_t6")
}
