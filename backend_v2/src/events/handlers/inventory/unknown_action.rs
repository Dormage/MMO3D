use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryRequest};
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    _action: String,
) -> Result<Vec<Event>> {
    if request.combat == 2 {
        return common::reject(
            sim,
            request,
            "Finish active combat before using equipment or services.",
        );
    }
    common::reject(sim, request, "Unknown inventory operation.")
}
