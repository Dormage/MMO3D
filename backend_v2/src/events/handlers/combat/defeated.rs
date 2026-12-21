use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::actions;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, killer: Option<i64>) -> Result<Vec<Event>> {
    let Some(dead) = sim.combat.actor_mut(actor) else {
        return Ok(Vec::new());
    };
    if dead.dead {
        return Ok(Vec::new());
    }
    dead.dead = true;
    dead.hp = 0;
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
            events.extend(actions::interrupt(sim, id, action_id, "target defeated"));
        }
    }
    if sim
        .combat
        .actor(actor)
        .is_some_and(|monster| monster.is_monster())
        && let Some((region, due)) = sim.monsters.died(actor, sim.tick)
    {
        events.push(Event::Scheduled {
            at: due,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterPopulationDue { region })),
        });
    }
    let black_dragon = sim
        .combat
        .actor(actor)
        .and_then(|monster| monster.species())
        .is_some_and(|species| species == "black_dragon");
    if black_dragon {
        for id in sim.monsters.dismiss_brood() {
            events.push(Event::Scheduled {
                at: sim.tick.saturating_add(1),
                phase: Phase::Cleanup,
                event: Box::new(Event::Combat(CombatEvent::MonsterRemove { actor: id })),
            });
        }
    }
    if sim
        .combat
        .actor(actor)
        .is_some_and(|monster| monster.is_monster())
    {
        events.push(Event::Scheduled {
            at: sim.tick.saturating_add(1),
            phase: Phase::Cleanup,
            event: Box::new(Event::Combat(CombatEvent::MonsterRemove { actor })),
        });
    }
    let _ = killer;
    Ok(events)
}
