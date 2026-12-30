use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::game::models::movement::MovementOwner;
use crate::game::services::gathering;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    _conn: Option<crate::ids::ConnId>,
    _sequence: u16,
    actor: i64,
    target: i64,
    action_id: Option<u64>,
) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if action_id.is_some_and(|id| {
        actor_ref
            .action
            .as_ref()
            .is_some_and(|action| action.id != id)
    }) {
        return Ok(Vec::new());
    }
    if actions::executing(actor_ref, sim.tick) {
        return Ok(Vec::new());
    }
    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    if owner == Some(MovementOwner::Forced) {
        return Ok(Vec::new());
    }
    if target == 0 {
        return Ok(super::cancel_requested::cancel(sim, actor));
    }
    if !common::inspectable(sim, actor, target) {
        common::message(sim, actor, "Target unavailable");
        return Ok(Vec::new());
    }
    let hostile = sim.combat.hostile(actor, target);
    let target_ref = sim.combat.actor(target);
    let target_is_hero = target_ref.is_some_and(|value| value.is_hero());
    if target_is_hero && !hostile {
        let party = actor_ref.party.is_some()
            && actor_ref.party == target_ref.and_then(|value| value.party);
        let text = if actor_ref.arena_match.is_some() {
            "Team mate"
        } else if party {
            "Party member"
        } else if actor_ref.duel_start.is_some()
            || target_ref.is_some_and(|value| value.duel_start.is_some())
        {
            "Player unavailable during a duel"
        } else if !actor_ref.safe && target_ref.is_some_and(|value| value.safe) {
            "This player is in a safe zone"
        } else {
            "Safe zone: press J to challenge this player"
        };
        common::message(sim, actor, text);
        return Ok(Vec::new());
    }
    let chest = target_ref
        .and_then(|value| value.species())
        .is_some_and(crate::game::services::population::is_chest);
    if actor_ref.safe && !target_is_hero && !chest {
        common::message(sim, actor, "Leave the safe zone to fight");
        return Ok(Vec::new());
    }
    if actor_ref.controlled(&sim.catalogs.combat) {
        return Ok(Vec::new());
    }
    if sim.tick < actor_ref.duel_ready {
        return Ok(Vec::new());
    }
    // One request keeps following and swinging until the player moves, picks
    // another target or cancels. Repeating it must not break the pursuit.
    let engaged =
        actor_ref.target == Some(target) && actor_ref.pending_skill.is_none() && !actor_ref.manual;
    gathering::release_work(sim, actor);
    if !engaged || owner != Some(MovementOwner::CombatChase) {
        sim.world.stop(actor, sim.tick as i64);
    }
    let mut events = Vec::new();
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        if actor_ref
            .action
            .as_ref()
            .is_some_and(|action| action.resolved || action.interrupted)
        {
            actor_ref.action = None;
            actor_ref.suspended_action = None;
        }
        actor_ref.target = Some(target);
        actor_ref.inspected = None;
        actor_ref.pending_skill = None;
        actor_ref.manual = false;
        actor_ref.resume = None;
        if !engaged {
            actor_ref.route = 0;
            actor_ref.lost_since = 0;
        }
        actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
    }
    if let Some(event) = actions::schedule_auto_attack(sim, actor, sim.tick) {
        events.push(event);
    }
    Ok(events)
}
