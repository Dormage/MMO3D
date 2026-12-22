use anyhow::Result;

use crate::events::{DuelOutcome, Event};
use crate::game::models::nav::Point;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::{cancel_requested, common, duel_end, target_requested};

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    target: i32,
    accept: bool,
) -> Result<Vec<Event>> {
    let Some(actor) = common::begin(sim, conn, sequence) else {
        return Ok(Vec::new());
    };
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    let id = actor.id;
    let target_id = i64::from(target);
    let Some(actor_ref) = sim.combat.actor(id) else {
        return Ok(Vec::new());
    };
    if target_id <= 0
        || actor_ref.opponent != Some(target_id)
        || !actor_ref.invited
        || actor_ref.duel_start.is_some()
    {
        return Ok(Vec::new());
    }
    let other_valid = sim
        .combat
        .actor(target_id)
        .is_some_and(|other| other.is_hero() && other.hp > 0);
    if !accept || sim.tick >= actor_ref.expires || !other_valid || actor_ref.hp <= 0 {
        let outcome = if accept {
            DuelOutcome::Unavailable
        } else {
            DuelOutcome::Declined
        };
        return Ok(duel_end::end(sim, id, outcome));
    }
    if let Some(actor_ref) = sim.combat.actor_mut(id) {
        actor_ref.invited = false;
    }
    let mut events = Vec::new();
    for player in [id, target_id] {
        events.extend(cancel_requested::cancel(sim, player));
        let point = sim
            .world
            .snapshot(player)
            .map(|snapshot| snapshot.position)
            .or_else(|| sim.combat.actor(player).and_then(|actor| actor.point))
            .unwrap_or(Point::new(0, 0, 0));
        if let Some(actor_ref) = sim.combat.actor_mut(player) {
            actor_ref.duel_start = Some(point);
            actor_ref.duel_ready = sim.tick + 300;
            actor_ref.message.clear();
        }
    }
    for (player, opponent) in [(id, target_id), (target_id, id)] {
        events.extend(target_requested::handle(
            sim, None, 0, player, opponent, None,
        )?);
    }
    Ok(events)
}
