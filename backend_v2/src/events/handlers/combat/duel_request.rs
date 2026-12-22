use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    target: i32,
) -> Result<Vec<Event>> {
    let Some(actor) = common::begin(sim, conn, sequence) else {
        return Ok(Vec::new());
    };
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    let Some(actor_ref) = sim.combat.actor(actor.id) else {
        return Ok(Vec::new());
    };
    let target_id = i64::from(target);
    let valid = actor_ref.hp > 0
        && !actor_ref.controlled(&sim.catalogs.combat)
        && actor_ref.opponent.is_none()
        && target_id > 0
        && target_id != actor.id
        && sim.combat.actor(target_id).is_some_and(|opponent| {
            opponent.is_hero()
                && opponent.hp > 0
                && opponent.opponent.is_none()
                && match (actor_ref.region.as_deref(), opponent.region.as_deref()) {
                    (Some(left), Some(right)) => left == right,
                    _ => true,
                }
        });
    if !valid {
        common::message(sim, actor.id, "Duel unavailable");
        return Ok(Vec::new());
    }
    let expires = sim.tick.saturating_add(1500);
    if let Some(actor_ref) = sim.combat.actor_mut(actor.id) {
        actor_ref.opponent = Some(target_id);
        actor_ref.expires = expires;
        actor_ref.message = "Duel invitation sent".to_string();
    }
    if let Some(opponent) = sim.combat.actor_mut(target_id) {
        opponent.opponent = Some(actor.id);
        opponent.invited = true;
        opponent.expires = expires;
    }
    Ok(Vec::new())
}
