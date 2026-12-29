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
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "drop")? else {
        return Ok(Vec::new());
    };
    let result = (|| {
        let player = sim
            .world
            .snapshot(request.id)
            .ok_or_else(|| "Invalid request.".to_string())?;
        let anchor = sim.world.anchor(request.id).unwrap_or(player.position);
        let command = Command {
            action: Some("drop".to_string()),
            src,
            uid,
            ..Command::default()
        };
        prepared.bag.drop_item(
            &command,
            &player.region,
            player.position,
            anchor,
            sim.now_ms,
            &sim.catalogs.items,
        )?;
        Ok(OpOutcome::committed())
    })();
    common::finish(sim, prepared, result)
}
