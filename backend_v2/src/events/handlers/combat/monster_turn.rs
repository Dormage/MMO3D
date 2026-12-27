//! Monster turn phases that must run around effect ticks.
//!
//! Java's `Battle.turn(Mob)` checks ward and prison heartbeats, runs
//! `effects(m)`, selects an attack, and then regenerates. Splitting these
//! phases into ordered events preserves that order while keeping state access
//! inside handlers.

use anyhow::Result;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event};
use crate::game::combat::core::{effects, geometry::distance};
use crate::game::combat::monsters;
use crate::game::combat::state::monster::MonsterMemory;
use crate::sim::state::Sim;

/// Percent of maximum health restored per second while a monster recovers
/// after losing its target. Most monster definitions have `regen: 0`.
const RECOVERY_HEAL_PERCENT: i32 = 20;

/// Most movement speed percent a boss gains from fury. Movement caps at 250.
const FURY_SPEED: i32 = 150;

fn recovery_heal(max_hp: i32) -> i32 {
    if max_hp <= 0 {
        return 0;
    }
    (max_hp.saturating_mul(RECOVERY_HEAL_PERCENT) / 100).max(1)
}

fn regen_timer(actor: &crate::game::combat::state::actor::Combatant) -> Option<u64> {
    actor.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Timer { key, due_tick } if key == "regen" => Some(*due_tick),
        _ => None,
    })
}

pub(super) fn set_timer(
    actor: &mut crate::game::combat::state::actor::Combatant,
    key: &str,
    due_tick: u64,
) {
    for memory in &mut actor.memory {
        if let MonsterMemory::Timer {
            key: existing,
            due_tick: due,
        } = memory
            && existing == key
        {
            *due = due_tick;
            return;
        }
    }
    actor.memory.push(MonsterMemory::Timer {
        key: key.to_string(),
        due_tick,
    });
}

pub(super) fn set_regen_timer(
    actor: &mut crate::game::combat::state::actor::Combatant,
    due_tick: u64,
) {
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

/// Extra percent of damage a boss has gained from a long fight.
pub(super) fn fury(sim: &Sim, actor: i64) -> i32 {
    let Some(monster) = sim.combat.actor(actor) else {
        return 0;
    };
    let Some(definition) = monster
        .species()
        .and_then(|species| sim.catalogs.combat.monster(species))
        .filter(|definition| definition.fury_after_ms > 0)
    else {
        return 0;
    };
    let started = monster.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Timer { key, due_tick } if key == "fury" => Some(*due_tick),
        _ => None,
    });
    let Some(started) = started else {
        return 0;
    };
    let fought_ms = sim.tick.saturating_sub(started) as i64 * 10;
    let over_ms = (fought_ms - i64::from(definition.fury_after_ms)).max(0);
    (over_ms * i64::from(definition.fury_percent) / 1000).min(5000) as i32
}

/// Forget how long the fight lasted once the boss gives up on everyone.
pub(super) fn calm(actor: &mut crate::game::combat::state::actor::Combatant) {
    actor
        .memory
        .retain(|memory| !matches!(memory, MonsterMemory::Timer { key, .. } if key == "fury"));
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

pub(super) fn heartbeat(sim: &mut Sim, actor: i64, now: u64) -> Vec<Event> {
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
                            monsters::live_position(&sim.world, owner)
                                .is_some_and(|owner_point| distance(owner_point, point) <= 16.0)
                        })
                    })
            });
        if expired {
            if let Some(monster) = sim.combat.actor_mut(actor) {
                set_ward(monster, 0, 0, 0);
            }
            events.extend(effects::clear_effects(&mut sim.combat, &catalog, actor));
            if let Some(monster) = sim.combat.actor_mut(actor) {
                monster.hp = original;
            }
            if let Some(owner) = sim.combat.actor_mut(owner) {
                owner.message = if definition.collector {
                    format!("{} collected the debt.", definition.seal_name())
                } else {
                    format!("The eclipse restored {}.", definition.seal_name())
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
                trapped.message =
                    format!("The prison held. {} regenerated!", definition.seal_name());
            }
            if let Some(monster) = sim.combat.actor_mut(actor) {
                set_prison(monster, 0, 0, 0);
            }
            events.extend(effects::clear_effects(&mut sim.combat, &catalog, actor));
            if let Some(monster) = sim.combat.actor_mut(actor) {
                monster.hp = original;
            }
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
    events
}

pub(super) fn regenerate(sim: &mut Sim, actor: i64, now: u64) -> Vec<Event> {
    let Some(definition) = sim
        .combat
        .actor(actor)
        .and_then(|actor| actor.species())
        .and_then(|species| sim.catalogs.combat.monster(species))
        .cloned()
    else {
        return Vec::new();
    };
    let mut events = Vec::new();

    let (targeted, recovering, hp, max_hp) =
        sim.combat
            .actor(actor)
            .map_or((false, false, 0, 0), |actor| {
                (
                    actor.target.is_some(),
                    actor.recovering(),
                    actor.hp,
                    actor.max_hp(),
                )
            });
    let due = sim.combat.actor(actor).and_then(regen_timer).unwrap_or(0);
    if targeted || hp >= max_hp {
        if let Some(actor_mut) = sim.combat.actor_mut(actor) {
            actor_mut.set_recovering(false);
            set_regen_timer(actor_mut, now + 500);
        }
    } else if now >= due {
        let before = sim.combat.actor(actor).map_or(0, |actor| actor.hp);
        let amount = if recovering {
            recovery_heal(max_hp)
        } else {
            definition.regen
        };
        let healed = sim
            .combat
            .actor_mut(actor)
            .map_or(0, |actor| actor.heal(amount));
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
            if actor_mut.hp >= actor_mut.max_hp() {
                actor_mut.set_recovering(false);
            }
            set_regen_timer(actor_mut, now + 100);
        }
    }

    let slow = sim.combat.actor(actor).map_or(0, |monster| {
        50 * monster.count("wall_slow")
            + 20 * monster.count("impale_slow")
            + 10 * monster.count("chilled")
            + 18 * monster.count("trident_slow")
            + 6 * monster.count("spear_slow")
    });
    if definition.fury_after_ms > 0
        && let Some(monster) = sim.combat.actor_mut(actor)
        && monster.target.is_some()
        && !monster
            .memory
            .iter()
            .any(|memory| matches!(memory, MonsterMemory::Timer { key, .. } if key == "fury"))
    {
        set_timer(monster, "fury", now);
    }
    // A furious boss ends up slightly faster than a running player.
    let speed_percent = 100 + definition.move_bonus - slow + fury(sim, actor).min(FURY_SPEED);
    if let Some(monster) = sim.combat.actor_mut(actor)
        && let Some(movement) = monster.movement.as_mut()
    {
        movement.set_speed_percent(speed_percent);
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

    let hold_until = sim.combat.actor(actor).map_or(0, |monster| {
        let impact = monster.action.as_ref().is_some_and(|action| {
            !action.resolved && !action.interrupted && action.resolve_tick > now
        });
        if monster.stunned() || impact || monster.count("nature_root") > 0 {
            now + 6
        } else {
            0
        }
    });
    if let Some(monster) = sim.combat.actor_mut(actor) {
        set_timer(monster, "hold", hold_until);
    }
    events
}

fn next_step(tick: u64) -> u64 {
    tick.div_ceil(5) * 5
}

fn next_wake(now: u64) -> u64 {
    (now / 5 + 1) * 5
}

pub(super) fn heartbeat_due(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if actor_ref
        .species()
        .is_some_and(crate::game::combat::raid::DragonRaid::handles)
    {
        return Ok(Vec::new());
    }
    if !super::common::battle_active(sim, actor_ref) {
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            actor,
            super::common::next_battle_step(sim),
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterHeartbeatDue { actor }),
        )]);
    }
    if !sim.tick.is_multiple_of(5) {
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            actor,
            next_step(sim.tick),
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterHeartbeatDue { actor }),
        )]);
    }
    let mut events = heartbeat(sim, actor, sim.tick);
    events.push(crate::events::scheduled_turn(
        sim,
        actor,
        next_wake(sim.tick),
        Phase::Simulation,
        Event::Combat(CombatEvent::MonsterHeartbeatDue { actor }),
    ));
    Ok(events)
}

pub(super) fn regen_due(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if actor_ref
        .species()
        .is_some_and(crate::game::combat::raid::DragonRaid::handles)
    {
        return Ok(Vec::new());
    }
    if !actor_ref.recovering() && !super::common::battle_active(sim, actor_ref) {
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            actor,
            super::common::next_battle_step(sim),
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterRegenDue { actor }),
        )]);
    }
    if !sim.tick.is_multiple_of(5) {
        return Ok(vec![crate::events::scheduled_turn(
            sim,
            actor,
            next_step(sim.tick),
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterRegenDue { actor }),
        )]);
    }
    let mut events = regenerate(sim, actor, sim.tick);
    events.push(crate::events::scheduled_turn(
        sim,
        actor,
        next_wake(sim.tick),
        Phase::Simulation,
        Event::Combat(CombatEvent::MonsterRegenDue { actor }),
    ));
    Ok(events)
}
