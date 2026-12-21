//! Remove a dead monster after its death events have run.

use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if sim
        .combat
        .actor(actor)
        .is_none_or(|monster| !monster.is_monster())
    {
        return Ok(Vec::new());
    }
    let ids: Vec<i64> = sim.combat.actors.keys().copied().collect();
    let mut events = Vec::new();
    for id in ids {
        let action_id = sim
            .combat
            .actor(id)
            .and_then(|other| other.action.as_ref())
            .filter(|action| action.target == Some(actor) || id == actor)
            .map(|action| action.id);
        if let Some(other) = sim.combat.actor_mut(id) {
            if other.target == Some(actor) {
                other.target = None;
                other.target_generation += 1;
                if other.is_monster() {
                    other.set_returning(true);
                }
            }
            if id == actor {
                other.target = None;
            }
        }
        if let Some(action_id) = action_id {
            events.extend(actions::interrupt(sim, id, action_id, "target removed"));
        }
    }
    sim.combat.remove_actor(actor);
    Ok(events)
}
