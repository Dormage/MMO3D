use anyhow::Result;

use crate::events::Event;
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::services::gathering;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    gathering::release_work(sim, actor);
    let Some(removed) = sim.combat.remove_actor(actor) else {
        return Ok(Vec::new());
    };
    for other in sim.combat.actors.values_mut() {
        if other.target == Some(removed.id) {
            other.target = None;
            other.target_generation = other.target_generation.saturating_add(1);
            if other.is_monster() {
                other.memory.retain(|memory| {
                    !matches!(
                        memory,
                        MonsterMemory::Returning
                    )
                });
                other.memory.push(MonsterMemory::Returning);
            }
        }
        if other.inspected == Some(removed.id) {
            other.inspected = None;
        }
    }
    Ok(Vec::new())
}
