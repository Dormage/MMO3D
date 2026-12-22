//! Pull an idle monster onto an attacker, matching population retaliation.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::sim::state::Sim;

/// Population `retaliate`. It only changes an untargeted slot; a monster
/// already fighting someone keeps its target. The lair records retaliation
/// separately from the target so a stale target cannot wake it.
pub(super) fn retaliate(sim: &mut Sim, actor: i64, source: i64) -> Vec<Event> {
    let Some(monster) = sim.combat.actor(actor) else {
        return Vec::new();
    };
    if !monster.is_monster() || monster.dead || monster.hp <= 0 || monster.target.is_some() {
        return Vec::new();
    }
    if let Some(monster_mut) = sim.combat.actor_mut(actor) {
        monster_mut.target = Some(source);
        monster_mut.target_generation += 1;
        monster_mut.set_returning(false);
        monster_mut.set_retaliating(true);
    }
    vec![
        super::monster_decide_due::wake(sim, actor, 1),
        crate::events::scheduled_turn(
            sim,
            actor,
            sim.tick + 1,
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterThinkDue {
                actor,
                target: Some(source),
            }),
        ),
    ]
}

pub(super) fn handle(sim: &mut Sim, actor: i64, source: i64) -> Result<Vec<Event>> {
    Ok(retaliate(sim, actor, source))
}
