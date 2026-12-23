//! Per-region combat presentation queue.
//!
//! The old server kept a list of `[kind, from, to, key, amount]` tuples on the
//! regional battle. The new loop produces the same tuples from combat events
//! and the frame builder drains them once per tick.

use crate::game::models::combat::CombatEvent;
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
    let to = if positive_target(kind) {
        to
    } else if sim.combat.actor(to).is_some_and(|actor| actor.is_hero()) {
        -to
    } else {
        to
    };
    let event = CombatEvent {
        kind: kind.to_string(),
        from,
        to,
        key: key.to_string(),
        amount,
    };
    sim.frame_events
        .entry(region.to_string())
        .or_default()
        .push(event);
}

/// Events whose `to` field names the victim as a positive id. Incoming events
/// use the hero victim for `_hero`; `duel_hit` has its own hero branch, so
/// signing it negative would leave the client without a victim.
fn positive_target(kind: &str) -> bool {
    matches!(
        kind,
        "swing" | "hurt" | "down" | "monster_impact" | "duel_hit"
    )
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
pub fn take(sim: &mut Sim, region: &str) -> Vec<CombatEvent> {
    sim.frame_events.remove(region).unwrap_or_default()
}
