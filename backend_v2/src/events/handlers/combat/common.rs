//! Gate and battle-clock helpers shared by combat handlers.

use crate::events::DuelOutcome;
use crate::events::event::Event;
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) struct Actor {
    pub id: i64,
}

/// Java only calls `Battle.step` while the region's battle has heroes. The
/// dragon lair always steps because its population is owned by that battle.
/// Actors without a region only exist in focused tests.
pub(super) fn battle_active(
    sim: &Sim,
    actor: &crate::game::combat::state::actor::Combatant,
) -> bool {
    let Some(region) = actor.region.as_deref() else {
        return true;
    };
    region == "dragon_lair" || crate::game::services::battle::region_occupied(sim, region)
}

/// Java's `DragonRaid.turn` resets a sleeping lair actor before it calls
/// `effects(m)`. The separate effect events must not tick or expire while that
/// early return still applies.
pub(super) fn sleeping_lair_raid(
    sim: &Sim,
    actor: &crate::game::combat::state::actor::Combatant,
) -> bool {
    actor.region.as_deref() == Some("dragon_lair")
        && actor.target.is_none()
        && actor
            .species()
            .is_some_and(crate::game::combat::raid::DragonRaid::handles)
        && !sim.monsters.awakened("dragon_lair")
}

pub(super) use crate::game::combat::core::cleanup::DUEL_RADIUS;
/// Ticks a hero may stay outside the duel area before losing the duel.
pub(super) const DUEL_RETURN: u64 = 300;

/// Track one duelist against the duel area. The hero whose countdown runs out
/// first forfeits. Leaving in the same tick ends the duel without a loser.
fn duel_area(sim: &mut Sim, id: i64) -> Option<DuelOutcome> {
    let now = sim.tick;
    let position = sim.world.snapshot(id).map(|value| value.position);
    let actor = sim.combat.actor(id)?;
    let center = actor.duel_start?;
    let point = position.or(actor.point)?;
    let rival = actor
        .opponent
        .and_then(|rival| sim.combat.actor(rival))
        .map_or(0, |rival| rival.duel_leave);
    let actor = sim.combat.actor_mut(id)?;
    if crate::game::combat::core::geometry::horizontal_distance(center, point) <= DUEL_RADIUS {
        actor.duel_leave = 0;
        return None;
    }
    if actor.duel_leave == 0 {
        actor.duel_leave = now + DUEL_RETURN;
    }
    (now >= actor.duel_leave).then_some(if rival == actor.duel_leave {
        DuelOutcome::Ended
    } else {
        DuelOutcome::Forfeit
    })
}

/// Java `Battle.turn(Hero)` checks duel distance and invitation expiry before
/// it runs the hero's effects. Effect handlers call this first so a duel that
/// ends at a battle step clears effects before their tick events run.
pub(super) fn resolve_duel(sim: &mut Sim, id: i64) -> Vec<Event> {
    let now = sim.tick;
    let outcome = match sim.combat.actor(id) {
        Some(actor) if actor.is_hero() && actor.opponent.is_some() => {
            if actor.duel_start.is_some() {
                duel_area(sim, id)
            } else {
                (now >= actor.expires).then_some(DuelOutcome::InvitationExpired)
            }
        }
        _ => None,
    };
    outcome
        .map(|outcome| super::duel_end::end(sim, id, outcome))
        .unwrap_or_default()
}

/// Next five-tick battle step after the current tick.
pub(super) fn next_battle_step(sim: &Sim) -> u64 {
    crate::game::combat::core::time::step_ceiling(sim.tick + 1)
}

/// Match Java's `handle` prologue: no session disconnects, a transferring
/// session ignores the message, and every accepted combat message updates ack.
pub(super) fn begin(sim: &mut Sim, conn: ConnId, sequence: u16) -> Option<Actor> {
    let Some(session) = sim.sessions.get(&conn) else {
        sim.disconnect(conn);
        return None;
    };
    if session.transferring {
        return None;
    }
    let actor = Actor {
        id: session.character_id,
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    Some(actor)
}

/// Forces the next five-tick combat frame for this connection even when its
/// durable state did not change, so request acknowledgements are not delayed.
pub(super) fn mark_reply(sim: &mut Sim, conn: ConnId) {
    sim.combat_replies.insert(conn);
}

pub(super) fn defeated(sim: &Sim, id: i64) -> bool {
    if let Some(actor) = sim.combat.actor(id) {
        return actor.dead || actor.hp <= 0;
    }
    sim.heroes.get(&id).is_none_or(|hero| hero.unit.hp <= 0)
}

/// Convert a signed wire target id into an actor id. Zero means no target.
pub(super) fn wire_actor(target: i32) -> i64 {
    if target == 0 {
        0
    } else {
        i64::from(target).unsigned_abs() as i64
    }
}

/// True when the target can be inspected by the actor: living, visible,
/// distinct, and within 30 metres.
pub(super) fn inspectable(sim: &Sim, actor: i64, target: i64) -> bool {
    crate::game::combat::core::actions::inspectable(sim, actor, target)
}

/// Java's `Battle.turn` target check: a hero target must still be hostile,
/// while a monster target only needs to exist and be alive. Both must be
/// visible and within thirty metres.
pub(super) fn target_available(sim: &Sim, actor: i64, target: i64) -> bool {
    if target == 0 || target == actor {
        return false;
    }
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_ref) = sim.combat.actor(target) else {
        return false;
    };
    if target_ref.dead || target_ref.hp <= 0 {
        return false;
    }
    if actor_ref.region.is_some()
        && target_ref.region.is_some()
        && actor_ref.region != target_ref.region
    {
        return false;
    }
    if target_ref.is_hero() && !sim.combat.hostile(actor, target) {
        return false;
    }
    let from = sim
        .world
        .snapshot(actor)
        .map(|snapshot| snapshot.position)
        .or(actor_ref.point);
    let to = if target_ref.is_hero() {
        sim.world
            .snapshot(target)
            .map(|snapshot| snapshot.position)
            .or(target_ref.point)
    } else {
        target_ref.point
    };
    match (from, to) {
        (Some(from), Some(to)) => crate::game::combat::core::geometry::distance(from, to) <= 30.0,
        _ => false,
    }
}

/// Set the message the next combat frame sends to one hero.
pub(super) fn message(sim: &mut Sim, actor: i64, text: &str) {
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.message = text.to_string();
    }
}

/// Ticks between two routes of one automatic pursuit.
const REROUTE: u64 = 20;
/// Ticks a pursuit keeps looking for a way before it gives up.
const GIVE_UP: u64 = 200;

/// Follow a target that is out of reach. One failed route is normal while the
/// target runs past obstacles. False means that no way was found for a while.
pub(super) fn follow(sim: &mut Sim, actor: i64, target: i64) -> bool {
    let now = sim.tick;
    if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| now < actor.route)
    {
        return true;
    }
    let found = crate::game::combat::core::actions::target_anchor(sim, target)
        .is_some_and(|anchor| sim.world.chase(actor, anchor, now as i64));
    let Some(actor_ref) = sim.combat.actor_mut(actor) else {
        return false;
    };
    actor_ref.route = now + REROUTE;
    if found {
        actor_ref.lost_since = 0;
        return true;
    }
    if actor_ref.lost_since == 0 {
        actor_ref.lost_since = now.max(1);
    }
    if now < actor_ref.lost_since + GIVE_UP {
        return true;
    }
    actor_ref.lost_since = 0;
    false
}
