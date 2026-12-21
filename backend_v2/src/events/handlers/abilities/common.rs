//! Shared execution path for one generated ability event.

use anyhow::Result;

use crate::events::{AbilityAction, Event};
use crate::game::combat::core::actions;
use crate::game::services::battle;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, action: AbilityAction, key: &str) -> Result<Vec<Event>> {
    if action.phase.is_some() {
        return actions::handle_phase(sim, action, key);
    }
    let slot = usize::from(action.slot);
    let current = sim
        .heroes
        .get(&action.actor)
        .map(|hero| hero.action(slot, &sim.catalogs.items));
    if current.as_deref() != Some(key) {
        if let Some(conn) = action.conn
            && let Some(session) = sim.sessions.get_mut(&conn)
        {
            session.rejected = true;
        }
        return Ok(Vec::new());
    }
    let used = match action.target {
        Some(target) => battle::use_on(sim, &action.region, action.actor, slot, i64::from(target)),
        None => battle::use_skill(sim, &action.region, action.actor, slot),
    };
    if let Some(conn) = action.conn
        && let Some(session) = sim.sessions.get_mut(&conn)
    {
        session.rejected = action.slot == 0 || !used;
    }
    Ok(Vec::new())
}
