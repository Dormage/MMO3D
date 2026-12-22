use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::Command;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    station: i32,
    shop: Option<String>,
    offer: String,
    dest: String,
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "buy")? else {
        return Ok(Vec::new());
    };
    let near_station = sim.world.near_service(request.id, station);
    let at_market = common::at_market(sim, request.id);
    let command = Command {
        action: Some("buy".to_string()),
        station,
        shop,
        offer: Some(offer),
        dest,
        ..Command::default()
    };
    let result = prepared
        .bag
        .trade(
            &command,
            near_station,
            at_market,
            || Ok(String::new()),
            &sim.catalogs.items,
        )
        .map(|outcome| {
            OpOutcome::committed()
                .sale(outcome.sale)
                .audit_opt(outcome.audit_reason)
        });
    common::finish(sim, prepared, result)
}
