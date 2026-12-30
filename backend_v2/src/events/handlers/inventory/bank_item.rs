use anyhow::Result;

use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryRequest};
use crate::game::models::inventory::{Command, require};
use crate::sim::state::Sim;

#[allow(clippy::too_many_arguments)]
pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    bank: String,
    src: String,
    dest: String,
    uid: i64,
    from: i32,
    to: i32,
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "bank_item")? else {
        return Ok(Vec::new());
    };
    let near_banker = sim.world.near_service(request.id, 103);
    let command = Command {
        action: Some("bank_item".to_string()),
        bank: Some(bank),
        src,
        dest,
        uid,
        from,
        to,
        ..Command::default()
    };
    let items = &sim.catalogs.items;
    // Goods handed in here could be taken out in another city without the walk.
    let hidden = prepared.bag.banked_contraband(items);
    let result = prepared
        .bag
        .bank(&command, near_banker, items)
        .and_then(|()| {
            require(
                prepared.bag.banked_contraband(items) <= hidden,
                "The bank does not take smuggled goods.",
            )
        })
        .map(|()| OpOutcome::committed());
    common::finish(sim, prepared, result)
}
