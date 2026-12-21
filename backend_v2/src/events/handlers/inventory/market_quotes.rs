use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::require;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, request: InventoryRequest) -> Result<Vec<Event>> {
    let Some(prepared) = common::prepare(sim, request, "market_quotes")? else {
        return Ok(Vec::new());
    };
    let at_market = common::at_market(sim, request.id);
    let result = require(at_market, "Visit the Black Market.").map(|()| OpOutcome::no_commit());
    common::finish(sim, prepared, result)
}
