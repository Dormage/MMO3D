use anyhow::Result;

use crate::events::Event;
use crate::game::services::quest::{self, Cause};
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    cause: Cause,
    target: &str,
    tier: Option<i32>,
    quantity: i32,
) -> Result<Vec<Event>> {
    quest::progress(sim, id, cause, target, tier, quantity);
    Ok(Vec::new())
}
