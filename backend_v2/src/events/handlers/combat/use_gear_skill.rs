use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::combat::core::{actions, geometry};
use crate::game::combat::state::action::ActionSource;
use crate::game::models::movement::MovementOwner;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

/// Route one gear skill press into the action lifecycle.
///
/// A targeted skill that is out of range queues itself as `pending_skill` and
/// asks the world to chase the target, matching the old hero turn.
pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    slot: u8,
    dx: i16,
    dz: i16,
    target: Option<i32>,
) -> Result<Vec<Event>> {
    let Some(actor) = common::begin(sim, conn, sequence) else {
        return Ok(Vec::new());
    };
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    let Some(actor_ref) = sim.combat.actor(actor.id).cloned() else {
        return Ok(Vec::new());
    };
    let owner = sim
        .world
        .snapshot(actor.id)
        .map(|snapshot| snapshot.owner);
    if owner == Some(MovementOwner::Forced) {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if !actor_ref.has_heading {
        if let Some(actor_ref) = sim.combat.actor_mut(actor.id) {
            actor_ref.heading = (dx, dz);
            actor_ref.has_heading = true;
        }
    }
    let key = actor_ref
        .abilities
        .get(&slot)
        .cloned()
        .unwrap_or_default();
    if key.is_empty() {
        common::message(sim, actor.id, "Equip gear first");
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let Some(ability) = sim.catalogs.combat.ability(&key).cloned() else {
        common::message(sim, actor.id, "Equip gear first");
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    };
    let expected = actor_ref.inspected.or(actor_ref.target);
    if let Some(intended) = target.filter(|value| *value != 0) {
        let intended = common::wire_actor(intended);
        if Some(intended) != expected {
            common::message(sim, actor.id, "Target changed. Select again.");
            set_rejected(sim, conn, true);
            return Ok(Vec::new());
        }
    }
    let inspecting = actor_ref.inspected.is_some();
    let chosen = expected;
    let targeted = ability.trigger_range > 0;
    if targeted && inspecting && !common::inspectable(sim, actor.id, chosen.unwrap_or(0)) {
        common::message(sim, actor.id, "Target cannot be attacked");
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let target_point = chosen
        .and_then(|target| sim.combat.actor(target))
        .and_then(|target| target.point);
    let target_radius = chosen
        .and_then(|target| sim.combat.actor(target))
        .map_or(0.0, |target| target.radius);
    let close = actor_ref
        .point
        .zip(target_point)
        .is_some_and(|(from, to)| geometry::distance(from, to) <= 30.0);
    let in_range = targeted
        && chosen.is_some()
        && actor_ref.point.zip(target_point).is_some_and(|(from, to)| {
            if !geometry::in_range_of(
                Some(from),
                Some(to),
                target_radius,
                f64::from(ability.trigger_range),
            ) {
                return false;
            }
            actor_ref
                .region
                .as_deref()
                .is_none_or(|region| sim.world.clear(region, from, to))
        });
    let mut events = Vec::new();
    if targeted && !in_range {
        let chase = slot > 0
            && !actor_ref.rooted(&sim.catalogs.combat)
            && close
            && target_point.is_some();
        if chase {
            let target_id = chosen.unwrap_or(0);
            let changed = actor_ref.target != Some(target_id);
            if let Some(actor_ref) = sim.combat.actor_mut(actor.id) {
                actor_ref.target = Some(target_id);
                actor_ref.inspected = None;
                actor_ref.pending_skill = Some(slot);
                actor_ref.manual = false;
                if changed {
                    actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
                }
            }
            if let Some(point) = target_point {
                events.push(Event::Movement(MovementEvent::ChaseRequested {
                    id: actor.id,
                    target: point,
                    tick: sim.tick as i64,
                }));
            }
            set_rejected(sim, conn, slot == 0);
            return Ok(events);
        }
        if slot > 0 {
            common::message(sim, actor.id, "Select a target in clear range");
        }
        set_rejected(sim, conn, true);
        return Ok(events);
    }
    if owner == Some(MovementOwner::CombatChase)
        || sim
            .world
            .snapshot(actor.id)
            .is_some_and(|snapshot| snapshot.moving)
    {
        events.push(Event::Movement(MovementEvent::StopRequested {
            id: actor.id,
            tick: sim.tick as i64,
        }));
    }
    if let Some(actor_ref) = sim.combat.actor_mut(actor.id) {
        if inspecting {
            actor_ref.target = chosen;
            actor_ref.inspected = None;
            actor_ref.manual = false;
        }
        actor_ref.pending_skill = None;
    }
    let target = if targeted { chosen } else { None };
    match actions::start(
        sim,
        actor.id,
        ActionSource::Equipment { slot },
        slot,
        &key,
        target,
    ) {
        Ok(started) => {
            set_rejected(sim, conn, slot == 0);
            events.extend(started);
            Ok(events)
        }
        Err(error) => {
            if !error.is_empty() {
                let text = match error.as_str() {
                    "Ability unavailable" => "Equip gear first",
                    "Target out of range" => "Select a target in clear range",
                    other => other,
                };
                common::message(sim, actor.id, text);
            }
            set_rejected(sim, conn, true);
            Ok(events)
        }
    }
}

fn set_rejected(sim: &mut Sim, conn: ConnId, rejected: bool) {
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.rejected = rejected;
    }
}
