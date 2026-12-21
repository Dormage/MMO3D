//! A direct attack pulls an idle monster onto its attacker.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, source: i64) -> Result<Vec<Event>> {
    let Some(monster) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if monster.dead || monster.hp <= 0 || monster.target.is_some() || !monster.is_monster() {
        return Ok(Vec::new());
    }
    if !sim.combat.hostile(actor, source) {
        return Ok(Vec::new());
    }
    if let Some(monster_mut) = sim.combat.actor_mut(actor) {
        monster_mut.target = Some(source);
        monster_mut.target_generation += 1;
    }
    if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| actor.action.is_none())
    {
        return Ok(vec![Event::Scheduled {
            at: sim.tick + 1,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
                actor,
                target: Some(source),
            })),
        }]);
    }
    Ok(Vec::new())
}
