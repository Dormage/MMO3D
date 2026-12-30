use anyhow::Result;

use crate::events::Event;
use crate::events::event::Phase;
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    if let Some(end_tick) = sim
        .combat
        .actor(actor)
        .and_then(|actor| actor.action.as_ref())
        .filter(|action| action.id == action_id)
        .map(|action| action.end_tick)
        .filter(|end_tick| sim.tick < *end_tick)
    {
        return Ok(vec![Event::Scheduled {
            at: end_tick,
            phase: Phase::Unlock,
            event: Box::new(Event::Combat(crate::events::CombatEvent::ActionUnlocked {
                actor,
                action_id,
            })),
        }]);
    }
    if let Some(actor) = sim.combat.actor_mut(actor)
        && actor
            .action
            .as_ref()
            .is_some_and(|action| action.id == action_id)
    {
        actor.action = actor.suspended_action.take().map(|action| *action);
    }
    if let Some(hero) = sim.combat.actor_mut(actor)
        && hero.is_hero()
    {
        // Keep swinging at the target. Walking away sets `manual`, and nobody
        // leaves stealth without asking for it.
        if hero.action.is_some()
            || hero.manual
            || hero.pending_skill.is_some()
            || hero.gathering.is_some()
            || hero.target.is_none()
            || hero.count("stealth") > 0
        {
            return Ok(Vec::new());
        }
        // A new generation retires an approach that was already scheduled.
        hero.target_generation = hero.target_generation.saturating_add(1);
        return Ok(actions::schedule_auto_attack(sim, actor, sim.tick)
            .into_iter()
            .collect());
    }
    let next = actions::schedule_monster_think(sim, actor, sim.tick + 1);
    Ok(next.into_iter().collect())
}
