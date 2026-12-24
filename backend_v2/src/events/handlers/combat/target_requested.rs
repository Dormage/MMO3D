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
    if actions::cast_action(actor_ref).is_some_and(|action| sim.tick >= action.commit_tick) {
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
        let region = actor_ref.region.as_deref().unwrap_or_default();
        let open_pvp = region == "graveyard" || region == "arena";
        let text = if party {
            "Party member"
        } else if open_pvp || actor_ref.duel_start.is_some() {
            "Player unavailable during a duel"
        } else {
            "Safe zone: press J to challenge this player"
        };
        common::message(sim, actor, text);
        return Ok(Vec::new());
    }
    if actions::cast_action(actor_ref).is_some() || actor_ref.controlled(&sim.catalogs.combat) {
        return Ok(Vec::new());
    }
    // Each accepted request starts one swing. Ignore clicks during a
    // cooldown or an approach already in progress for the same target.
    if sim.tick
        < actor_ref
            .next_attack
            .max(actor_ref.gcd_until)
            .max(actor_ref.duel_ready)
        || (actor_ref.target == Some(target)
            && actor_ref.pending_skill.is_none()
            && owner == Some(MovementOwner::CombatChase))
    {
        return Ok(Vec::new());
    }
    gathering::release_work(sim, actor);
    sim.world.stop(actor, sim.tick as i64);
    let mut events = actions::take_stealth(sim, actor);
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
        actor_ref.route = 0;
        actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
    }
    if let Some(event) = actions::schedule_auto_attack(sim, actor, sim.tick) {
        events.push(event);
    }
    Ok(events)
}
