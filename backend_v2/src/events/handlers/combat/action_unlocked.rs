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
            event: Box::new(Event::Combat(
                crate::events::CombatEvent::ActionUnlocked { actor, action_id },
            )),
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
    let next = if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| actor.is_monster())
    {
        actions::schedule_monster_think(sim, actor, sim.tick + 1)
    } else {
        actions::schedule_auto_attack(sim, actor, sim.tick + 1)
    };
    Ok(next.into_iter().collect())
}
