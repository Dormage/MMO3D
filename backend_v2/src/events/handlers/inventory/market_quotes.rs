use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::require;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, request: InventoryRequest) -> Result<Vec<Event>> {
    let (id, reply) = (request.id, request.reply);
    let Some(prepared) = common::prepare(sim, request, "market_quotes")? else {
        return Ok(Vec::new());
    };
    let at_market = common::at_market(sim, id);
    let result = require(at_market, "Visit the Black Market.").map(|()| OpOutcome::no_commit());
    let events = common::finish(sim, prepared, result)?;
    common::send_offers(sim, id, reply);
    Ok(events)
}
