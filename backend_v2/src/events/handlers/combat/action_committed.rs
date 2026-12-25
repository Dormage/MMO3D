use anyhow::Result;

use crate::events::{CombatEvent, Event, Phase};
use crate::game::combat::core::{actions, time};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    let Some(action) = sim
        .combat
        .actor(actor)
        .and_then(|actor| actor.action.clone())
    else {
        return Ok(Vec::new());
    };
    if action.id != action_id || action.interrupted {
        return Ok(Vec::new());
    }
    if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| actor.is_monster())
    {
        let inactive = sim
            .combat
            .actor(actor)
            .is_some_and(|actor| !super::common::battle_active(sim, actor));
        if inactive {
            return Ok(vec![crate::events::scheduled_turn(
                sim,
                actor,
                super::common::next_battle_step(sim),
                Phase::Simulation,
                Event::Combat(CombatEvent::ActionCommitted { actor, action_id }),
            )]);
        }
        if let Some(state) = sim
            .combat
            .actor_mut(actor)
            .and_then(|actor| actor.action.as_mut())
            && state.id == action_id
        {
            state.committed = true;
        }
        return Ok(Vec::new());
    }
    let cooldown = sim
        .catalogs
        .combat
        .ability(&action.ability_key)
        .map_or(0, |definition| definition.cooldown_ms);
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    let reduction = actor_ref.cooldown_reduction();
    let speed = actor_ref.combat_speed();
    let monster_interval = actor_ref
        .species()
        .and_then(|species| sim.catalogs.combat.monster(species))
        .map(|definition| {
            if definition.interval_ms > 0 {
                definition.interval_ms
            } else if action.slot == 0 {
                1500
            } else {
                2500
            }
        });
    // Java starts cooldowns at the raw execution time even when the turn
    // that commits them waits for the next five-tick battle step.
    let commit_tick = action.commit_tick;
    let cooldown_end = commit_tick + time::cooldown_ticks(cooldown, reduction);
    let gcd_end = commit_tick + time::gcd_ticks(500, reduction);
    let next_attack =
        monster_interval.map(|interval| commit_tick + time::adjusted_ticks(interval, speed));
    let Some(actor_mut) = sim.combat.actor_mut(actor) else {
        return Ok(Vec::new());
    };
    actor_mut.gcd_until = gcd_end;
    if let Some(next_attack) = next_attack {
        actor_mut.next_attack = next_attack;
    }
    if action.slot != 0
        && let Some(uid) = actor_mut.item_uids.get(&action.slot).copied()
    {
        actor_mut.item_cooldowns.insert(uid, cooldown_end);
    }
    if let Some(state) = actor_mut.action.as_mut()
        && state.id == action_id
    {
        state.committed = true;
    }
    Ok(actions::consume_target_skill_cast(sim, actor, &action))
}
