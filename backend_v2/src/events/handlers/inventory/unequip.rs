use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::Command;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    src: String,
    dest: String,
    uid: i64,
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "unequip")? else {
        return Ok(Vec::new());
    };
    let command = Command {
        action: Some("unequip".to_string()),
        src,
        dest,
        uid,
        ..Command::default()
    };
    let result = prepared
        .bag
        .move_item(&command, &sim.catalogs.items)
        .map(|()| OpOutcome::committed());
    common::finish(sim, prepared, result)
}
