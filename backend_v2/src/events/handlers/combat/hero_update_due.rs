use anyhow::Result;

use crate::events::event::{Event, Phase};
use crate::events::{CombatEvent, DuelOutcome, MovementEvent};
use crate::game::combat::core::actions;
use crate::game::combat::state::action::ActionSource;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

use super::{cancel_requested, duel_end};

const UPDATE: u64 = 5;
const REGEN_PERIOD: u64 = 100;

/// Hero turn. This runs every five ticks like the old `Battle.turn` and keeps
/// the non-action housekeeping in the same order: revive, control, forced
/// movement, rings, speed, action, target cleanup, and auto attack.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(actor) = sim.combat.actor(id) else {
        return Ok(Vec::new());
    };
    if !actor.is_hero() {
        return Ok(Vec::new());
    }
    let now = sim.tick;
    if actor.dead || actor.hp <= 0 {
        let due = actor.revive_at;
        if due == 0 {
            return Ok(Vec::new());
        }
        if now < due {
            return Ok(vec![update_due(id, due)]);
        }
        if let Some(actor) = sim.combat.actor_mut(id) {
            actor.hp = actor.max_hp();
            actor.dead = false;
            actor.revive_at = 0;
            actor.target = None;
            actor.inspected = None;
            actor.pending_skill = None;
            actor.engaged_until = 0;
            actor.aggressive = false;
            actor.foes.clear();
            actor.next_regen = now;
        }
        crate::events::presentation::push(sim, Some(id), "revive", id, 0, "", 0);
        return Ok(vec![
            Event::Movement(MovementEvent::Revive { id }),
            update_due(id, now + UPDATE),
        ]);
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

    // Java follows the active edge after the first ten ticks of a manual move.
    let snapshot = sim.world.snapshot(id);
    let moving = snapshot.as_ref().is_some_and(|value| value.moving);
    let owner = snapshot.as_ref().map(|value| value.owner);
    if owner == Some(MovementOwner::Manual)
        && now as i64 - sim.combat.actor(id).map_or(0, |actor| actor.heading_tick) > 10
        && let Some(edge) = sim.world.location(id)
        && edge.end != edge.start
        && let Some(actor) = sim.combat.actor_mut(id)
    {
        actor.heading = (edge.end.x - edge.start.x, edge.end.y - edge.start.y);
    }

    let inspected_gone = sim.combat.actor(id).and_then(|actor| actor.inspected).is_some_and(
        |inspected| {
            !sim.combat
                .actor(inspected)
                .is_some_and(|target| target.hp > 0)
        },
    );
    if let Some(actor) = sim.combat.actor_mut(id) {
        actor.foes.retain(|_, until| *until > now);
        if actor.engaged_until <= now {
            actor.engaged_until = 0;
            actor.aggressive = false;
        }
        if inspected_gone {
            actor.inspected = None;
        }
    }

    let rooted = sim.combat.actor(id).is_some_and(|actor| actor.rooted(&catalog));
    if rooted && moving {
        events.push(Event::Movement(MovementEvent::StopRequested {
            id,
            tick: now as i64,
        }));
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
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }
    if owner == Some(MovementOwner::Forced) {
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }

    let speed = sim.combat.actor(id).map_or(100, |actor| actor.move_speed());
    events.push(Event::Movement(MovementEvent::SpeedChanged {
        id,
        percent: speed,
    }));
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

    if sim
        .combat
        .actor(id)
        .is_some_and(|actor| actions::cast_action(actor).is_some())
    {
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }

    let invalid_target = sim.combat.actor(id).and_then(|actor| {
        let target = actor.target?;
        let point = actor.point;
        let target_actor = sim.combat.actor(target)?;
        let dead = target_actor.dead || target_actor.hp <= 0;
        let hostile = sim.combat.hostile(id, target);
        let stealth = target_actor.has_tag(&catalog, "stealth");
        let far = match (point, target_actor.point) {
            (Some(from), Some(to)) => {
                crate::game::combat::core::geometry::distance(from, to) > 30.0
            }
            _ => true,
        };
        (dead || !hostile || stealth || far).then_some(())
    });
    if invalid_target.is_some() {
        if let Some(actor) = sim.combat.actor_mut(id) {
            actor.target = None;
            actor.inspected = None;
            actor.pending_skill = None;
            actor.target_generation = actor.target_generation.saturating_add(1);
        }
        if owner == Some(MovementOwner::CombatChase) {
            events.push(Event::Movement(MovementEvent::StopRequested {
                id,
                tick: now as i64,
            }));
        }
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }

    let target = sim.combat.actor(id).and_then(|actor| actor.target);
    if target.is_none() {
        let regen = sim.combat.actor(id).and_then(|actor| {
            if now < actor.next_regen {
                return None;
            }
            let amount = 9 + actor.base_regen();
            let missing = actor.hp < actor.max_hp();
            Some((amount, missing))
        });
        if let Some((amount, missing)) = regen {
            let mossbound = missing
                && sim.combat.actor(id).is_some_and(|actor| {
                    actor.effects.entries().iter().any(|effect| {
                        catalog.effect(&effect.effect_id).is_some_and(|definition| {
                            definition.tags.iter().any(|tag| tag == "ring")
                                && definition.tags.iter().any(|tag| tag == "regeneration")
                        })
                    })
                });
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.heal(amount);
                actor.next_regen = now + REGEN_PERIOD;
            }
            if mossbound {
                crate::events::presentation::push(sim, Some(id), "ring", id, 0, "rest", 0);
            }
        }
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }
    let target = target.unwrap_or(0);
    if owner == Some(MovementOwner::Manual) {
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }

    let pending = sim
        .combat
        .actor(id)
        .and_then(|actor| actor.pending_skill.map(|slot| (slot, actor.target)));
    if let Some((slot, Some(target))) = pending {
        let Some(actor) = sim.combat.actor(id) else {
            return Ok(events);
        };
        let blocked = rooted || (slot > 0 && actor.silenced(&catalog));
        let key = actor.abilities.get(&slot).cloned().unwrap_or_default();
        if blocked || key.is_empty() {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.pending_skill = None;
            }
            events.push(Event::Movement(MovementEvent::StopRequested {
                id,
                tick: now as i64,
            }));
            events.push(update_due(id, now + UPDATE));
            return Ok(events);
        }
        let range = sim
            .catalogs
            .combat
            .ability(&key)
            .map_or(0.0, |ability| f64::from(ability.trigger_range));
        if actions::target_in_range(sim, id, target, range) {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.pending_skill = None;
                actor.manual = false;
            }
            events.push(Event::Movement(MovementEvent::StopRequested {
                id,
                tick: now as i64,
            }));
            let source = if slot == 0 {
                ActionSource::AutoAttack
            } else {
                ActionSource::Equipment { slot }
            };
            if let Ok(started) = actions::start(sim, id, source, slot, &key, Some(target)) {
                events.extend(started);
            }
            events.push(update_due(id, now + UPDATE));
            return Ok(events);
        }
        let route = sim.combat.actor(id).map_or(0, |actor| actor.route);
        if now >= route
            && let Some(target_point) = sim.combat.actor(target).and_then(|value| value.point)
        {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.route = now + 40;
            }
            if sim.world.chase(id, target_point, now as i64) {
                events.push(Event::Movement(MovementEvent::MoveStarted {
                    id,
                    owner: MovementOwner::CombatChase,
                }));
            } else {
                events.extend(cancel_requested::cancel(sim, id));
            }
        }
        events.push(update_due(id, now + UPDATE));
        return Ok(events);
    }

    let key = sim
        .combat
        .actor(id)
        .and_then(|actor| actor.abilities.get(&0).cloned())
        .unwrap_or_else(|| "melee_auto_attack".to_string());
    let range = sim
        .catalogs
        .combat
        .ability(&key)
        .map_or(0.0, |ability| f64::from(ability.trigger_range));
    if actions::target_in_range(sim, id, target, range) {
        if moving || owner == Some(MovementOwner::CombatChase) {
            events.push(Event::Movement(MovementEvent::StopRequested {
                id,
                tick: now as i64,
            }));
        }
        if let Ok(started) = actions::start(sim, id, ActionSource::AutoAttack, 0, &key, Some(target)) {
            events.extend(started);
        }
    } else {
        let manual = sim.combat.actor(id).is_some_and(|actor| actor.manual);
        let route = sim.combat.actor(id).map_or(0, |actor| actor.route);
        if !manual && !rooted && now >= route
            && let Some(target_point) = sim.combat.actor(target).and_then(|value| value.point)
        {
            if let Some(actor) = sim.combat.actor_mut(id) {
                actor.route = now + 40;
            }
            if sim.world.chase(id, target_point, now as i64) {
                events.push(Event::Movement(MovementEvent::MoveStarted {
                    id,
                    owner: MovementOwner::CombatChase,
                }));
            } else {
                events.extend(cancel_requested::cancel(sim, id));
                if let Some(actor) = sim.combat.actor_mut(id) {
                    actor.message = "No clear approach".to_string();
                }
            }
        }
    }
    events.push(update_due(id, now + UPDATE));
    Ok(events)
}

fn update_due(id: i64, at: u64) -> Event {
    Event::Scheduled {
        at,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::HeroUpdateDue { actor: id })),
    }
}
