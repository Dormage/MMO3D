use anyhow::Result;

use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(
    _sim: &mut Sim,
    _source: i64,
    _target: i64,
    _amount: i32,
    _absorbed: i32,
    _hp_before: i32,
    _hp_after: i32,
) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
