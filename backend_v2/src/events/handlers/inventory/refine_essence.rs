use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, request: InventoryRequest, station: i32) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "refine_essence")? else {
        return Ok(Vec::new());
    };
    let near_station = sim.world.near_service(request.id, station);
    let result = {
        let mut random = rand::rng();
        prepared
            .bag
            .refine_station(
                "refine_essence",
                station,
                sim.now_ms,
                near_station,
                &mut random,
                &sim.catalogs.items,
            )
            .map(|()| OpOutcome::committed())
    };
    common::finish(sim, prepared, result)
}
