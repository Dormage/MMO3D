use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::Command;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    bank: String,
    deposit: Option<bool>,
    amount: i64,
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "bank_gold")? else {
        return Ok(Vec::new());
    };
    let near_banker = sim.world.near_service(request.id, 103);
    let command = Command {
        action: Some("bank_gold".to_string()),
        bank: Some(bank),
        deposit,
        amount,
        ..Command::default()
    };
    let result = prepared
        .bag
        .bank(&command, near_banker, &sim.catalogs.items)
        .map(|()| OpOutcome::committed());
    common::finish(sim, prepared, result)
}
