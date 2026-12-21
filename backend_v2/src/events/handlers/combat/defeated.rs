use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, DuelOutcome, Event, MovementEvent, presentation};
use crate::game::combat::core::effects;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, actor: i64, killer: Option<i64>) -> Result<Vec<Event>> {
    let Some(dead) = sim.combat.actor(actor).cloned() else {
        return Ok(Vec::new());
    };
    if dead.dead {
        return Ok(Vec::new());
    }
    let hero = dead.is_hero();
    let monster = dead.is_monster();
    let species = dead.species().unwrap_or_default().to_string();
    let mut events = Vec::new();
    if let Some(dead) = sim.combat.actor_mut(actor) {
        dead.dead = true;
        dead.hp = 0;
        dead.target = None;
        dead.pending_skill = None;
        if hero {
            dead.revive_at = sim.tick.saturating_add(300);
            dead.engaged_until = 0;
            dead.aggressive = false;
            dead.foes.clear();
        }
        dead.suspended_action = None;
        if let Some(action) = dead.action.take() {
            presentation::push(
                sim,
                Some(actor),
                "cancel",
                actor,
                0,
                &action.ability_key,
                0,
            );
        }
    }
    if hero {
        let catalog = sim.catalogs.combat.clone();
        effects::clear_effects(&mut sim.combat, &catalog, actor);
        events.push(Event::Movement(MovementEvent::StopRequested {
            id: actor,
            tick: sim.tick as i64,
        }));
    }
    let ids: Vec<i64> = sim.combat.actors.keys().copied().collect();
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
            if other.inspected == Some(actor) {
                other.inspected = None;
            }
        }
        if let Some(action_id) = action_id {
            events.push(Event::Combat(CombatEvent::ActionCancelled {
                actor: id,
                action_id,
            }));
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
    let killer = killer.filter(|id| sim.combat.actor(*id).is_some());
    if monster {
        let from = killer
            .filter(|id| sim.combat.actor(*id).is_some_and(|actor| actor.is_hero()))
            .unwrap_or(0);
        presentation::push(
            sim,
            killer,
            "death",
            from,
            actor,
            &species,
            0,
        );
    } else if hero {
        let from = killer
            .filter(|id| sim.combat.actor(*id).is_some_and(|actor| actor.is_monster()))
            .unwrap_or(0);
        presentation::push(sim, killer, "down", from, actor, "", 0);
    }
    if hero && dead.duel_start.is_some() && dead.opponent.is_some() {
        events.push(Event::Combat(CombatEvent::DuelEndRequested {
            actor,
            outcome: DuelOutcome::Ended,
        }));
    }
    Ok(events)
}
