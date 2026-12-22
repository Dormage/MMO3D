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
    region == "dragon_lair"
        || !crate::game::services::battle::region_members(sim, region).is_empty()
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

/// Java `Battle.turn(Hero)` checks duel distance and invitation expiry before
/// it runs the hero's effects. Effect handlers call this first so a duel that
/// ends at a battle step clears effects before their tick events run.
pub(super) fn resolve_duel(sim: &mut Sim, id: i64) -> Vec<Event> {
    let now = sim.tick;
    let snapshot = sim.world.snapshot(id);
    let outcome = sim.combat.actor(id).and_then(|actor| {
        if !actor.is_hero() {
            return None;
        }
        actor.opponent?;
        if let Some(start) = actor.duel_start {
            let point = snapshot
                .as_ref()
                .map(|value| value.position)
                .or(actor.point)?;
            (crate::game::combat::core::geometry::distance(start, point) > 30.0)
                .then_some(DuelOutcome::Ended)
        } else {
            (now >= actor.expires).then_some(DuelOutcome::InvitationExpired)
        }
    });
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

/// Java records attack and skill packets by session region so the next
/// five-tick snapshot flushes even without a presentation event.
pub(super) fn mark_reply(sim: &mut Sim, conn: ConnId) {
    let region = sim
        .sessions
        .get(&conn)
        .map(|session| session.region.clone());
    if let Some(region) = region {
        sim.combat_replies.insert(region);
    }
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
    if target_ref.has_tag(&sim.catalogs.combat, "stealth") {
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
