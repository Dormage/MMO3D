use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::combat::core::{actions, effects, geometry, time};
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
    common::mark_reply(sim, conn);
    let Some(actor_ref) = sim.combat.actor(actor.id).cloned() else {
        return Ok(Vec::new());
    };
    if !actor_ref.has_heading
        && let Some(actor_ref) = sim.combat.actor_mut(actor.id)
    {
        actor_ref.heading = (i32::from(dx), i32::from(dz));
    }
    // Java's packet handler short-circuits `slot == 0 || useOn(...)`, so a
    // zero slot is rejected before the target assertion or any ability check.
    if slot == 0 {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let selected = actor_ref.inspected.or(actor_ref.target);
    if let Some(intended) = target {
        let intended = common::wire_actor(intended);
        if intended == 0 || Some(intended) != selected {
            common::message(sim, actor.id, "Target changed. Select again.");
            set_rejected(sim, conn, true);
            return Ok(Vec::new());
        }
    }
    if slot as usize >= crate::game::models::combat::SLOTS.len() {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if sim.tick < actor_ref.duel_ready {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if common::defeated(sim, actor.id) {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let owner = sim.world.snapshot(actor.id).map(|snapshot| snapshot.owner);
    if owner == Some(MovementOwner::Forced) {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if actor_ref.controlled(&sim.catalogs.combat) {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if slot > 0 && actor_ref.silenced(&sim.catalogs.combat) {
        common::message(sim, actor.id, "Silenced");
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let cast = actions::cast_action(&actor_ref).cloned();
    if cast
        .as_ref()
        .is_some_and(|action| sim.tick >= action.commit_tick)
    {
        common::message(sim, actor.id, "Action in progress");
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let key = actor_ref.abilities.get(&slot).cloned().unwrap_or_default();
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
    let basic = slot == 0;
    let item_ready = actor_ref
        .item_uids
        .get(&slot)
        .and_then(|uid| actor_ref.item_cooldowns.get(uid))
        .copied()
        .unwrap_or(0);
    if sim.tick < actor_ref.gcd_until || (slot > 0 && item_ready > sim.tick) {
        if !basic {
            common::message(sim, actor.id, "Ability is not ready");
        }
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if basic && sim.tick < actor_ref.next_attack {
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    if cast.is_some() {
        let instant = !basic
            && time::adjusted_ticks_for(&actor_ref, ability.cast_time_ms) == 0
            && time::adjusted_ticks_for(&actor_ref, ability.execution_time_ms) == 0;
        if basic || !instant {
            set_rejected(sim, conn, true);
            return Ok(Vec::new());
        }
    }
    let rooted_blink = crate::game::models::combat::base_key(&key) == "shoes_blink";
    if rooted_blink && actor_ref.rooted(&sim.catalogs.combat) {
        common::message(sim, actor.id, "Rooted");
        set_rejected(sim, conn, true);
        return Ok(Vec::new());
    }
    let targeted = ability.trigger_range > 0;
    let inspecting = targeted && actor_ref.inspected.is_some();
    let chosen = selected;
    if inspecting {
        let valid = chosen.is_some_and(|target| {
            sim.combat.hostile(actor.id, target) && common::inspectable(sim, actor.id, target)
        });
        if !valid {
            common::message(sim, actor.id, "Target cannot be attacked");
            set_rejected(sim, conn, true);
            return Ok(Vec::new());
        }
    }
    let target_point = chosen.and_then(|target| actions::combat_position(sim, target));
    let actor_point = actions::combat_position(sim, actor.id);
    let close = actor_point
        .zip(target_point)
        .is_some_and(|(from, to)| geometry::distance(from, to) <= 30.0);
    let in_range = targeted
        && chosen.is_some_and(|target| {
            actions::target_in_range(sim, actor.id, target, f64::from(ability.trigger_range))
        });
    let mut events = Vec::new();
    if targeted && !in_range {
        let chase_target = chosen.is_some_and(|target| {
            common::inspectable(sim, actor.id, target) && sim.combat.hostile(actor.id, target)
        });
        let chase = slot > 0 && !actor_ref.rooted(&sim.catalogs.combat) && close && chase_target;
        if chase
            && let Some(target_id) = chosen
            && let Some(anchor) = actions::target_anchor(sim, target_id)
            && sim.world.chase(actor.id, anchor, sim.tick as i64)
        {
            let target_id = chosen.unwrap_or(0);
            let changed = actor_ref.target != Some(target_id);
            if let Some(actor_ref) = sim.combat.actor_mut(actor.id) {
                actor_ref.target = Some(target_id);
                actor_ref.inspected = None;
                actor_ref.pending_skill = Some(slot);
                actor_ref.manual = false;
                actor_ref.route = sim.tick + 40;
                if changed {
                    actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
                }
            }
            events.push(Event::Movement(MovementEvent::MoveStarted {
                id: actor.id,
                owner: MovementOwner::CombatChase,
            }));
            set_rejected(sim, conn, false);
            return Ok(events);
        }
        if slot > 0 {
            common::message(sim, actor.id, "Select a target in clear range");
        }
        set_rejected(sim, conn, true);
        return Ok(events);
    }
    // Java cancels gathering work only after the preflight gates pass and
    // before adopting the selected target.
    let cancelled_work = sim
        .combat
        .actor(actor.id)
        .is_some_and(|actor_ref| actor_ref.gathering.is_some());
    if cancelled_work {
        events.extend(super::cancel_requested::cancel(sim, actor.id));
    }
    // Quick skills without a target do not need to stand still.
    let on_the_move = !targeted
        && !cancelled_work
        && time::adjusted_ticks_for(&actor_ref, ability.cast_time_ms) == 0
        && time::adjusted_ticks_for(&actor_ref, ability.execution_time_ms) == 0;
    let goal = (on_the_move && owner == Some(MovementOwner::Manual))
        .then(|| sim.world.remaining_route(actor.id).last().copied())
        .flatten();
    if !on_the_move {
        sim.world.stop(actor.id, sim.tick as i64);
    }
    if let Some(actor_ref) = sim.combat.actor_mut(actor.id) {
        if inspecting {
            actor_ref.target = chosen;
            actor_ref.inspected = None;
            actor_ref.manual = false;
        }
        actor_ref.pending_skill = None;
    }
    // Cancelling gathering work clears the selected target in Java. Only an
    // inspected target is restored before the cast is built.
    let target = if targeted && (!cancelled_work || inspecting) {
        chosen
    } else {
        None
    };
    let started = if targeted && target.is_none() {
        actions::start_with_lost_target(sim, actor.id, ActionSource::Equipment { slot }, slot, &key)
    } else {
        actions::start(
            sim,
            actor.id,
            ActionSource::Equipment { slot },
            slot,
            &key,
            target,
        )
    };
    match started {
        Ok(started) => {
            set_rejected(sim, conn, false);
            let catalog = sim.catalogs.combat.clone();
            events.extend(effects::consume_action_start(
                &mut sim.combat,
                &catalog,
                actor.id,
            ));
            for event in started {
                if matches!(event, Event::Scheduled { .. }) {
                    events.push(event);
                    continue;
                }
                events.extend(crate::events::handlers::dispatch_immediate(
                    sim,
                    event,
                    |child| !matches!(child, Event::Scheduled { .. }),
                ));
            }
            // Java resolves a zero-duration cast without storing it in
            // `Hero.cast`. Restore a windup that the instant action suspended
            // before another packet or the next turn can observe it.
            if let Some(actor_ref) = sim.combat.actor_mut(actor.id)
                && actor_ref.is_hero()
                && actor_ref
                    .action
                    .as_ref()
                    .is_some_and(|action| action.resolved && action.end_tick == action.started_tick)
            {
                actor_ref.action = actor_ref.suspended_action.take().map(|action| *action);
            }
            let owner = sim.world.snapshot(actor.id).map(|snapshot| snapshot.owner);
            if let Some(hero) = sim.combat.actor_mut(actor.id) {
                // A dash or blink replaced the walk. Continue it afterwards.
                hero.resume = goal.filter(|_| owner != Some(MovementOwner::Manual));
                if hero.count("stealth") > 0 && actor_ref.count("stealth") == 0 {
                    // Do not give away a new hiding place with the next swing.
                    hero.target_generation = hero.target_generation.saturating_add(1);
                }
            }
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
