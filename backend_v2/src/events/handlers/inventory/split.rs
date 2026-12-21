use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::Command;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    src: String,
    uid: i64,
    amount: i64,
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "split")? else {
        return Ok(Vec::new());
    };
    let command = Command {
        action: Some("split".to_string()),
        src,
        uid,
        amount,
        ..Command::default()
    };
    let result = prepared
        .bag
        .split(&command, &sim.catalogs.items)
        .map(|()| OpOutcome::committed());
    common::finish(sim, prepared, result)
}
