use anyhow::Result;

use crate::events::{DuelOutcome, Event};
use crate::game::combat::core::geometry::horizontal_distance;
use crate::game::models::nav::Point;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::{cancel_requested, common, duel_end};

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
    let place = |player: i64| {
        sim.world
            .snapshot(player)
            .map(|snapshot| snapshot.position)
            .or_else(|| sim.combat.actor(player).and_then(|actor| actor.point))
            .unwrap_or(Point::new(0, 0, 0))
    };
    let (here, there) = (place(id), place(target_id));
    // The duel area is centred between the two, so both must start inside it.
    let other_valid = horizontal_distance(here, there) <= common::DUEL_RADIUS * 2.0
        && sim
            .combat
            .actor(target_id)
            .is_some_and(|other| other.is_hero() && other.hp > 0);
    let center = Point::new(
        i32::midpoint(here.x, there.x),
        i32::midpoint(here.y, there.y),
        i32::midpoint(here.height, there.height),
    );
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
    for (player, opponent) in [(id, target_id), (target_id, id)] {
        events.extend(cancel_requested::cancel(sim, player));
        if let Some(actor_ref) = sim.combat.actor_mut(player) {
            // Select the opponent for the HUD without issuing an attack.
            actor_ref.target = Some(opponent);
            actor_ref.duel_start = Some(center);
            actor_ref.duel_leave = 0;
            actor_ref.duel_hp = Some(actor_ref.hp);
            actor_ref.duel_ready = sim.tick + 300;
            actor_ref.message.clear();
        }
    }
    Ok(events)
}
