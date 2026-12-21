use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::{Event, InventoryRequest};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, request: InventoryRequest) -> Result<Vec<Event>> {
    common::reject(sim, request, "Invalid request.")
}
