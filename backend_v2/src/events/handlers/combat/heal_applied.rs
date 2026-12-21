use anyhow::Result;

use crate::events::Event;
use crate::game::combat::state::action::DamageOrigin;
use crate::sim::state::Sim;

pub(super) fn handle(
    _sim: &mut Sim,
    _source: i64,
    _target: i64,
    _amount: i32,
    _hp_before: i32,
    _hp_after: i32,
    _origin: DamageOrigin,
) -> Result<Vec<Event>> {
    Ok(Vec::new())
}
