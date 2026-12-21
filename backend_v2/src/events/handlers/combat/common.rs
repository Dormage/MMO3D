//! Gate and battle-clock helpers shared by combat handlers.

use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) struct Actor {
    pub id: i64,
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
    let stealth = target_ref.effects.entries().iter().any(|effect| {
        sim.catalogs
            .combat
            .effect(&effect.effect_id)
            .is_some_and(|definition| definition.tags.iter().any(|tag| tag == "stealth"))
    });
    if stealth {
        return false;
    }
    let from = crate::game::combat::core::actions::combat_position(sim, actor);
    let to = crate::game::combat::core::actions::combat_position(sim, target);
    match (from, to) {
        (Some(from), Some(to)) => {
            crate::game::combat::core::geometry::distance(from, to) <= 30.0
        }
        _ => false,
    }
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
        (Some(from), Some(to)) => {
            crate::game::combat::core::geometry::distance(from, to) <= 30.0
        }
        _ => false,
    }
}

/// Set the message the next combat frame sends to one hero.
pub(super) fn message(sim: &mut Sim, actor: i64, text: &str) {
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.message = text.to_string();
    }
}
