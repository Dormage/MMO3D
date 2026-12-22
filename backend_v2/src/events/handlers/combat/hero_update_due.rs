use anyhow::Result;

use crate::events::event::{Event, Phase};
use crate::events::{CombatEvent, DuelOutcome, MovementEvent};
use crate::game::combat::core::actions;
use crate::game::combat::state::action::ActionSource;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

use super::{cancel_requested, common, duel_end};

const UPDATE: u64 = 5;
const REGEN_PERIOD: u64 = 100;

/// Hero turn. This runs every five ticks like the old `Battle.turn`: revive,
/// duel expiry, heading follow, control and forced movement, ring and speed,
/// action, inspection cleanup, target cleanup, and regen. The basic attack
/// branch is `AutoAttackDue`; this handler only drains `pending_skill`.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(actor) = sim.combat.actor(id) else {
        return Ok(Vec::new());
    };
    if !actor.is_hero() {
        return Ok(Vec::new());
    }
    if actor.frozen {
        return Ok(vec![update_due(sim, id, sim.tick + UPDATE)]);
    }
    let now = sim.tick;

    // Java `turn` and `down` leave target, effects, and timers in place on
    // death. Only the revive itself restores health and emits the event.
    if actor.dead || actor.hp <= 0 {
        if now >= actor.revive_at {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.hp = actor.max_hp();
                actor.dead = false;
            }
            crate::events::presentation::push(sim, Some(id), "revive", id, 0, "", 0);
            return Ok(vec![
                Event::Movement(MovementEvent::Revive { id }),
                update_due(sim, id, now + UPDATE),
            ]);
        }
        return Ok(vec![update_due(sim, id, now + UPDATE)]);
    }

    let catalog = sim.catalogs.combat.clone();
    let mut events = Vec::new();

    let duel_snapshot = sim.world.snapshot(id);
    let duel_outcome = sim.combat.actor(id).and_then(|actor| {
        actor.opponent?;
        if let Some(start) = actor.duel_start {
            let point = duel_snapshot
                .as_ref()
                .map(|value| value.position)
                .or(actor.point)?;
            (crate::game::combat::core::geometry::distance(start, point) > 30.0)
                .then_some(DuelOutcome::Ended)
        } else {
            (now >= actor.expires).then_some(DuelOutcome::InvitationExpired)
        }
    });
    if let Some(outcome) = duel_outcome {
        events.extend(duel_end::end(sim, id, outcome));
    }
    // Java's duel countdown pauses the whole hero turn before effects,
    // movement control, gathering, action, and basic attack handling.
    if sim
        .combat
        .actor(id)
        .is_some_and(|actor| now < actor.duel_ready)
    {
        return Ok(vec![update_due(sim, id, now + UPDATE)]);
    }

    // Java follows the active edge after the first ten ticks of a manual move.
    let snapshot = sim.world.snapshot(id);
    let owner = snapshot.as_ref().map(|value| value.owner);
    if owner == Some(MovementOwner::Manual)
        && now as i64 - sim.combat.actor(id).map_or(0, |actor| actor.heading_tick) > 10
        && let Some(edge) = sim.world.location(id)
        && edge.end != edge.start
        && let Some(actor) = sim.combat.actor_mut(id)
    {
        actor.heading = (edge.end.x - edge.start.x, edge.end.y - edge.start.y);
    }

    // Java advances gathering after effects and heading, before root checks.
    if sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.gathering.is_some())
    {
        events.extend(crate::events::handlers::gathering::advance_work(sim, id));
    }

    let rooted = sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.rooted(&catalog));
    if rooted {
        // Java stops movement synchronously here. The movement owner must be
        // current for the controlled, forced, ring, and pending branches below.
        sim.world.stop(id, now as i64);
    }
    let controlled = sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.controlled(&catalog));
    if controlled {
        if let Some(action) = sim.combat.actor(id).and_then(actions::cast_action) {
            events.push(Event::Combat(CombatEvent::ActionInterrupted {
                actor: id,
                action_id: action.id,
                reason: "controlled".to_string(),
            }));
        }
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    }

    let snapshot = sim.world.snapshot(id);
    let moving = snapshot.as_ref().is_some_and(|value| value.moving);
    let owner = snapshot.as_ref().map(|value| value.owner);
    if owner == Some(MovementOwner::Forced) {
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    }

    let starling = sim.combat.actor(id).is_some_and(|actor| {
        actor.effects.entries().iter().any(|effect| {
            catalog.effect(&effect.effect_id).is_some_and(|definition| {
                definition.tags.iter().any(|tag| tag == "ring")
                    && definition.tags.iter().any(|tag| tag == "movement")
            })
        })
    });
    if moving && starling {
        let stride = sim.combat.actor(id).map_or(0, |actor| actor.next_stride);
        if now >= stride {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.next_stride = now + 72;
            }
            crate::events::presentation::push(sim, Some(id), "ring", id, 0, "run", 0);
        }
    }

    let speed = sim.combat.actor(id).map_or(100, |actor| actor.move_speed());
    events.push(Event::Movement(MovementEvent::SpeedChanged {
        id,
        percent: speed,
    }));

    // An action scheduled its own commit and resolve events. A raw resolved
    // action still blocks the turn until the Unlock phase restores a suspended
    // windup or clears the slot, matching the early return after Java finish().
    let has_action = sim.combat.actor(id).is_some_and(|actor| {
        actor.action.is_some()
            || actor.suspended_action.is_some()
            || actions::cast_action(actor).is_some()
    });
    if has_action {
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    }

    let inspected = sim.combat.actor(id).and_then(|actor| actor.inspected);
    if inspected.is_some_and(|inspected| !common::inspectable(sim, id, inspected))
        && let Some(actor) = sim.combat.actor_mut(id)
    {
        actor.inspected = None;
    }

    let target = sim.combat.actor(id).and_then(|actor| actor.target);
    let Some(target) = target else {
        if let Some((amount, mossbound)) = sim.combat.actor(id).and_then(|actor| {
            if now < actor.next_regen {
                return None;
            }
            let amount = 9 + actor.base_regen();
            let mossbound = actor.hp < actor.max_hp()
                && actor.effects.entries().iter().any(|effect| {
                    catalog.effect(&effect.effect_id).is_some_and(|definition| {
                        definition.tags.iter().any(|tag| tag == "ring")
                            && definition.tags.iter().any(|tag| tag == "regeneration")
                    })
                });
            Some((amount, mossbound))
        }) {
            if mossbound {
                crate::events::presentation::push(sim, Some(id), "ring", id, 0, "rest", 0);
            }
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.heal(amount);
                actor.next_regen = now + REGEN_PERIOD;
            }
        }
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    };

    if !common::target_available(sim, id, target) {
        events.extend(cancel_requested::cancel(sim, id));
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    }
    if owner == Some(MovementOwner::Manual) {
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    }

    if let Some(slot) = sim.combat.actor(id).and_then(|actor| actor.pending_skill) {
        let Some(actor) = sim.combat.actor(id) else {
            return Ok(events);
        };
        let key = actor.abilities.get(&slot).cloned().unwrap_or_default();
        let row = !key.is_empty() && catalog.ability(&key).is_some();
        let blocked = rooted || actor.silenced(&catalog);
        if !row || blocked {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.pending_skill = None;
            }
            sim.world.stop(id, now as i64);
            if let Some(event) = actions::schedule_auto_attack(sim, id, now + 1) {
                events.push(event);
            }
            events.push(update_due(sim, id, now + UPDATE));
            return Ok(events);
        }
        let range = catalog
            .ability(&key)
            .map_or(0.0, |ability| f64::from(ability.trigger_range));
        if actions::target_in_range(sim, id, target, range) {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.pending_skill = None;
            }
            let source = if slot == 0 {
                ActionSource::AutoAttack
            } else {
                ActionSource::Equipment { slot }
            };
            match actions::start(sim, id, source, slot, &key, Some(target)) {
                Ok(started) => {
                    // Java `use` reaches its stop only after the preflight gates.
                    sim.world.stop(id, now as i64);
                    events.extend(started);
                }
                Err(message) => {
                    if !message.is_empty() {
                        common::message(sim, id, &message);
                    }
                    if let Some(event) = actions::schedule_auto_attack(sim, id, now + 1) {
                        events.push(event);
                    }
                }
            }
            events.push(update_due(sim, id, now + UPDATE));
            return Ok(events);
        }
        let route = sim.combat.actor(id).map_or(0, |actor| actor.route);
        if now >= route {
            if let Some(anchor) = actions::target_anchor(sim, target) {
                if let Some(actor) = sim.combat.actor_mut(id) {
                    actor.route = now + 40;
                }
                if sim.world.chase(id, anchor, now as i64) {
                    events.push(Event::Movement(MovementEvent::MoveStarted {
                        id,
                        owner: MovementOwner::CombatChase,
                    }));
                } else {
                    events.extend(cancel_requested::cancel(sim, id));
                }
            }
        }
        events.push(update_due(sim, id, now + UPDATE));
        return Ok(events);
    }

    // Basic attacks are scheduled by `AutoAttackDue`. This turn only keeps
    // housekeeping and pending skill resolution on the five tick cadence.
    events.push(update_due(sim, id, now + UPDATE));
    Ok(events)
}

fn update_due(sim: &Sim, id: i64, at: u64) -> Event {
    crate::events::scheduled_turn(
        sim,
        id,
        at,
        Phase::Simulation,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: id }),
    )
}
