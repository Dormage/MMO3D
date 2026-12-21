//! Gate and battle-clock helpers shared by combat handlers.

use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) struct Actor {
    pub id: i64,
    pub region: String,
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
        region: session.region.clone(),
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
    match (actor_ref.point, target_ref.point) {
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
