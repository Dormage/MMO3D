use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    if let Some(actor) = sim.combat.actor_mut(actor)
        && actor
            .action
            .as_ref()
            .is_some_and(|action| action.id == action_id)
    {
        actor.action = actor.suspended_action.take().map(|action| *action);
    }
    // Only monsters make another decision automatically. Heroes retain
    // their selection until the next explicit command.
    let next = actions::schedule_monster_think(sim, actor, sim.tick + 1);
    Ok(next.into_iter().collect())
}
