use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, request: InventoryRequest) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "pickup_nearby")? else {
        return Ok(Vec::new());
    };
    let in_reach = common::nearby(sim, request.id, &prepared.bag.drops);
    let result = prepared
        .bag
        .pickup("pickup_nearby", 0, &in_reach, &sim.catalogs.items)
        .map(|()| OpOutcome::committed());
    common::finish(sim, prepared, result)
}
