//! Periodic monster bookkeeping for contracts, prisons, enrage, and regen.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::effects;
use crate::game::combat::core::geometry::distance;
use crate::game::combat::state::monster::MonsterMemory;
use crate::sim::state::Sim;

fn regen_timer(actor: &crate::game::combat::state::actor::Combatant) -> Option<u64> {
    actor.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Timer { key, due_tick } if key == "regen" => Some(*due_tick),
        _ => None,
    })
}

fn set_regen_timer(actor: &mut crate::game::combat::state::actor::Combatant, due_tick: u64) {
    for memory in &mut actor.memory {
        if let MonsterMemory::Timer { key, due_tick: due } = memory
            && key == "regen"
        {
            *due = due_tick;
            return;
        }
    }
    actor.memory.push(MonsterMemory::Timer {
        key: "regen".to_string(),
        due_tick,
    });
}

fn set_ward(
    actor: &mut crate::game::combat::state::actor::Combatant,
    owner: i64,
    end_tick: u64,
    seals: i32,
) {
    for memory in &mut actor.memory {
        if matches!(memory, MonsterMemory::Ward { .. }) {
            *memory = MonsterMemory::Ward {
                owner,
                end_tick,
                seals,
            };
            return;
        }
    }
}

fn set_prison(
    actor: &mut crate::game::combat::state::actor::Combatant,
    target: i64,
    end_tick: u64,
    seals: i32,
) {
    for memory in &mut actor.memory {
        if matches!(memory, MonsterMemory::Prison { .. }) {
            *memory = MonsterMemory::Prison {
                target,
                end_tick,
                seals,
            };
            return;
        }
    }
}

fn update(sim: &mut Sim, actor: i64, now: u64) -> Vec<Event> {
    let Some(definition) = sim
        .combat
        .actor(actor)
        .and_then(|actor| actor.species())
        .and_then(|species| sim.catalogs.combat.monster(species))
        .cloned()
    else {
        return Vec::new();
    };
    let catalog = sim.catalogs.combat.clone();
    let mut events = Vec::new();
    let original = sim
        .combat
        .actor(actor)
        .map_or(0, |actor| actor.original_max_hp);

    if let Some((owner, end_tick, _)) = sim.combat.actor(actor).and_then(|actor| {
        actor.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Ward {
                owner,
                end_tick,
                seals,
            } => Some((*owner, *end_tick, *seals)),
            _ => None,
        })
    }) && owner != 0
    {
        let expired = now >= end_tick
            || !sim.combat.actor(owner).is_some_and(|owner| {
                owner.hp > 0
                    && sim.combat.actor(actor).is_some_and(|monster| {
                        monster.point.is_some_and(|point| {
                            owner
                                .point
                                .is_some_and(|owner_point| distance(owner_point, point) <= 16.0)
                        })
                    })
            });
        if expired {
            if let Some(monster) = sim.combat.actor_mut(actor) {
                set_ward(monster, 0, 0, 0);
                monster.hp = original;
                monster.effects.clear();
            }
            effects::rebuild_stats(&mut sim.combat, &catalog, actor);
            if let Some(owner) = sim.combat.actor_mut(owner) {
                owner.message = if definition.collector {
                    "Veyl collected the debt.".to_string()
                } else {
                    format!("The eclipse restored {}.", definition.name)
                };
            }
        }
    }
    if definition.ward_ms > 0
        && sim
            .combat
            .actor(actor)
            .is_some_and(|actor| actor.hp == actor.original_max_hp)
    {
        let ward = sim.combat.actor(actor).and_then(|monster| {
            monster.memory.iter().find_map(|memory| match memory {
                MonsterMemory::Ward {
                    owner,
                    end_tick,
                    seals,
                } => Some((*owner, *end_tick, *seals)),
                _ => None,
            })
        });
        if let Some((owner, end_tick, _)) = ward
            && let Some(actor_mut) = sim.combat.actor_mut(actor)
        {
            set_ward(actor_mut, owner, end_tick, 0);
        }
    }

    if let Some((prisoner, end_tick, _)) = sim.combat.actor(actor).and_then(|actor| {
        actor.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Prison {
                target,
                end_tick,
                seals,
            } => Some((*target, *end_tick, *seals)),
            _ => None,
        })
    }) && prisoner != 0
    {
        let trapped_has_effect = sim.combat.actor(prisoner).is_some_and(|actor| {
            actor.hp > 0 && actor.effects.find_by_key("bone_prison").is_some()
        });
        if now >= end_tick || !trapped_has_effect {
            let instance = sim
                .combat
                .actor(prisoner)
                .and_then(|trapped| trapped.effects.find_by_key("bone_prison"))
                .map(|effect| effect.id);
            if let Some(instance) = instance {
                events.extend(effects::remove(
                    &mut sim.combat,
                    &catalog,
                    prisoner,
                    instance,
                    crate::game::combat::state::effect::EffectRemoval::Expired,
                ));
            }
            if let Some(trapped) = sim.combat.actor_mut(prisoner) {
                trapped.message = "The prison held. Ossivar regenerated!".to_string();
            }
            if let Some(monster) = sim.combat.actor_mut(actor) {
                set_prison(monster, 0, 0, 0);
                monster.hp = original;
                monster.effects.clear();
            }
            effects::rebuild_stats(&mut sim.combat, &catalog, actor);
        }
    }
    if definition.bone_prison_ms > 0
        && sim
            .combat
            .actor(actor)
            .is_some_and(|actor| actor.hp == actor.original_max_hp)
    {
        let prison = sim.combat.actor(actor).and_then(|monster| {
            monster.memory.iter().find_map(|memory| match memory {
                MonsterMemory::Prison {
                    target,
                    end_tick,
                    seals,
                } => Some((*target, *end_tick, *seals)),
                _ => None,
            })
        });
        if let Some((target, end_tick, _)) = prison
            && let Some(actor_mut) = sim.combat.actor_mut(actor)
        {
            set_prison(actor_mut, target, end_tick, 0);
        }
    }

    let (targeted, hp, max_hp) = sim.combat.actor(actor).map_or((false, 0, 0), |actor| {
        (actor.target.is_some(), actor.hp, actor.max_hp())
    });
    let due = sim.combat.actor(actor).and_then(regen_timer);
    if !targeted || hp >= max_hp || due.is_none() {
        if let Some(actor_mut) = sim.combat.actor_mut(actor) {
            set_regen_timer(actor_mut, now + 500);
        }
    } else if now >= due.unwrap_or(u64::MAX) {
        let before = sim.combat.actor(actor).map_or(0, |actor| actor.hp);
        let healed = sim
            .combat
            .actor_mut(actor)
            .map_or(0, |actor| actor.heal(definition.regen));
        if healed > 0 {
            events.push(Event::Combat(CombatEvent::HealApplied {
                source: actor,
                target: actor,
                amount: healed,
                hp_before: before,
                hp_after: before + healed,
                origin: crate::game::combat::state::action::DamageOrigin::Passive,
            }));
        }
        if let Some(actor_mut) = sim.combat.actor_mut(actor) {
            set_regen_timer(actor_mut, now + 100);
        }
    }

    if (definition.enraged_windup_ms > 0 || definition.enraged_interval_ms > 0)
        && let Some(monster) = sim.combat.actor_mut(actor)
    {
        let enraged = monster.hp * 2 <= monster.original_max_hp;
        let present = monster
            .memory
            .iter()
            .any(|memory| matches!(memory, MonsterMemory::Enraged));
        if enraged && !present {
            monster.memory.push(MonsterMemory::Enraged);
        } else if !enraged && present {
            monster
                .memory
                .retain(|memory| !matches!(memory, MonsterMemory::Enraged));
        }
    }

    events
}

fn next_wake(actor: &crate::game::combat::state::actor::Combatant, now: u64) -> u64 {
    let mut next = now + 20;
    for memory in &actor.memory {
        match memory {
            MonsterMemory::Ward {
                owner: owner @ 1..,
                end_tick,
                ..
            } if *end_tick > now => next = next.min(*end_tick),
            MonsterMemory::Prison {
                target: prisoner @ 1..,
                end_tick,
                ..
            } if *end_tick > now => next = next.min(*end_tick),
            MonsterMemory::Timer { due_tick, .. } if *due_tick > now => {
                next = next.min(*due_tick);
            }
            _ => {}
        }
    }
    next.max(now + 1)
}

pub(super) fn handle(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    let mut events = update(sim, actor, sim.tick);
    let next = sim
        .combat
        .actor(actor)
        .map_or(sim.tick + 20, |actor_ref| next_wake(actor_ref, sim.tick));
    events.push(Event::Scheduled {
        at: next,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterUpdateDue { actor })),
    });
    Ok(events)
}
