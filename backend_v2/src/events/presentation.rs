//! Per-region combat presentation queue.
//!
//! The old server kept a list of `[kind, from, to, key, amount]` tuples on the
//! regional battle. The new loop produces the same tuples from combat events
//! and the frame builder drains them once per tick.

use serde_json::{Value, json};

use crate::sim::state::Sim;

/// Queue one presentation tuple. `to` is written with the wire convention:
/// hero targets are negative because the client resolves them from its hero
/// table with `_victim`.
pub fn push(
    sim: &mut Sim,
    by_actor: Option<i64>,
    kind: &str,
    from: i64,
    to: i64,
    key: &str,
    amount: i64,
) {
    let region = actor_region(sim, from)
        .or_else(|| by_actor.and_then(|id| actor_region(sim, id)))
        .or_else(|| actor_region(sim, to));
    let Some(region) = region else {
        return;
    };
    push_region(sim, &region, kind, from, to, key, amount);
}

/// Queue one presentation tuple for an explicit region.
pub fn push_region(
    sim: &mut Sim,
    region: &str,
    kind: &str,
    from: i64,
    to: i64,
    key: &str,
    amount: i64,
) {
    let to = if incoming(kind) {
        to
    } else if sim.combat.actor(to).is_some_and(|actor| actor.is_hero()) {
        -to
    } else {
        to
    };
    let event = json!([kind, from, to, key, amount]);
    sim.frame_events
        .entry(region.to_string())
        .or_default()
        .push(event);
}

/// Incoming events carry the hero victim as a positive id in `to`.
fn incoming(kind: &str) -> bool {
    matches!(kind, "swing" | "hurt" | "down" | "monster_impact")
}

fn actor_region(sim: &Sim, id: i64) -> Option<String> {
    sim.combat
        .actor(id)
        .and_then(|actor| match actor.arena_match {
            Some(match_id) => Some(format!("arena-{match_id}")),
            None => actor.region.clone(),
        })
}

/// Remove and return the queued events for one region.
pub fn take(sim: &mut Sim, region: &str) -> Vec<Value> {
    sim.frame_events.remove(region).unwrap_or_default()
}
