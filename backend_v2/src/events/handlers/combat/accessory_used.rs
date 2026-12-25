use anyhow::Result;

use crate::events::{Event, presentation};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, item: String, tier: i32) -> Result<Vec<Event>> {
    presentation::push(
        sim,
        Some(actor),
        "accessory",
        actor,
        0,
        &item,
        i64::from(tier),
    );
    Ok(Vec::new())
}
