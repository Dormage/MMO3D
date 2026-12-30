use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::sim::state::Sim;
use crate::storage::market::TuningChange;

pub(super) fn handle(sim: &mut Sim, change: TuningChange, reply: AdminReply) -> Result<Vec<Event>> {
    let result = match sim.market.tune(&change) {
        Ok(()) => Ok(json!({"message": "Saved. New offers are live."})),
        Err(error) => Err(AdminFailure::invalid(error.to_string())),
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
