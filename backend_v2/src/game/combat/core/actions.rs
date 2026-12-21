//! Dispatch one per-tier ability event phase to its plugin.
//!
//! The generated event enum routes every tier to this module. The plugin gets
//! a read-only `AbilityCtx` and returns events. This module applies no combat
//! math itself.

use anyhow::Result;

use crate::content::combat::{ConsumeTrigger, Trigger};
use crate::events::event::{Event, Phase};
use crate::events::{AbilityAction, AbilityEvent, CombatEvent};
use crate::game::combat::abilities;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::core::effects;
use crate::game::combat::core::{geometry, time};
use crate::game::combat::state::action::{AbilityPhase, ActionSource, ActionState};
use crate::game::combat::state::effect::EffectRemoval;
use crate::sim::state::Sim;

/// Validate a gear or monster command and put its action on the actor.
///
/// The returned events schedule the commit and resolve ticks. The action is
/// stored before this function returns, so a second command sees it.
pub fn start(
    sim: &mut Sim,
    actor_id: i64,
    source: ActionSource,
    slot: u8,
    key: &str,
    target: Option<i64>,
) -> Result<Vec<Event>, String> {
    let now = sim.tick;
    let definition = sim
        .catalogs
        .combat
        .ability(key)
        .cloned()
        .ok_or_else(|| "Ability unavailable".to_string())?;
    if abilities::get(key).is_none() {
        return Err("Ability unavailable".to_string());
    }
    let actor = sim
        .combat
        .actor(actor_id)
        .ok_or_else(|| "Actor is gone".to_string())?;
    if actor.dead || actor.hp <= 0 {
        return Err("You are defeated".to_string());
    }
    if actor.action.is_some() {
        return Err("Action in progress".to_string());
    }
    let catalog = &sim.catalogs.combat;
    if actor.controlled(catalog) {
        return Err("You cannot act".to_string());
    }
    if slot > 0 && actor.silenced(catalog) {
        return Err("Silenced".to_string());
    }
    if now < actor.gcd_until {
        return Err("Ability is not ready".to_string());
    }
    if actor.cooldowns.get(key).copied().unwrap_or(0) > now {
        return Err("Ability is not ready".to_string());
    }
    let basic = slot == 0;
    if basic && now < actor.next_attack {
        return Err(String::new());
    }
    let monster = actor
        .species()
        .and_then(|species| catalog.monster(species))
        .cloned();
    let range = match &monster {
        Some(monster) if slot == 0 => monster.reach,
        Some(monster) => monster.reach.min(f64::from(definition.trigger_range)),
        None => f64::from(definition.trigger_range),
    };
    let needs_target = monster.is_some() || definition.trigger_range > 0;
    let target = if needs_target {
        let target = target.ok_or_else(|| "Select a target in clear range".to_string())?;
        if target == actor_id || !sim.combat.hostile(actor_id, target) {
            return Err("Target cannot be attacked".to_string());
        }
        let target_ref = sim
            .combat
            .actor(target)
            .ok_or_else(|| "Target cannot be attacked".to_string())?;
        if target_ref.has_tag(catalog, "stealth") {
            return Err("Target cannot be attacked".to_string());
        }
        if range > 0.0 && !target_in_range(sim, actor_id, target, range) {
            return Err("Target out of range".to_string());
        }
        Some(target)
    } else {
        None
    };
    let speed = actor.combat_speed();
    let target_generation = actor.target_generation;
    let stealth: Vec<_> = actor
        .effects
        .entries()
        .iter()
        .filter(|effect| {
            catalog
                .effect(&effect.effect_id)
                .is_some_and(|definition| definition.tags.iter().any(|tag| tag == "stealth"))
        })
        .map(|effect| effect.id)
        .collect();
    let mut next_casts = None;
    let mut monster_interval = None;
    let (windup, execution) = if let Some(monster) = &monster {
        let nova = if monster.nova_radius > 0 {
            let casts = actor
                .memory
                .iter()
                .find_map(|memory| match memory {
                    crate::game::combat::state::monster::MonsterMemory::Nova { casts, .. } => {
                        Some(*casts)
                    }
                    _ => None,
                })
                .unwrap_or(0)
                + 1;
            next_casts = Some((casts, casts % 2 == 0));
            casts % 2 == 0
        } else {
            false
        };
        let (delay, interval) =
            time::monster_attack_timing(monster, &definition, actor, basic, nova);
        monster_interval = Some(interval);
        (delay, 0)
    } else {
        (
            time::adjusted_ticks_for(actor, definition.cast_time_ms),
            time::adjusted_ticks_for(actor, definition.execution_time_ms),
        )
    };
    let commit_tick = now + windup;
    let resolve_tick = commit_tick + execution;
    let monster_cooldown = monster
        .as_ref()
        .filter(|_| slot != 0)
        .map(|_| now + time::cooldown_ticks(definition.cooldown_ms, actor.cooldown_reduction()));
    let id = sim.combat.alloc_action_id();
    let state = ActionState::new(
        id,
        actor_id,
        source,
        slot,
        key.to_string(),
        crate::content::combat::tier_of(key),
        target,
        target_generation,
        now,
        commit_tick,
        resolve_tick,
        resolve_tick,
    );
    let actor = sim
        .combat
        .actor_mut(actor_id)
        .ok_or_else(|| "Actor is gone".to_string())?;
    actor.action = Some(state);
    if let Some((casts, active)) = next_casts {
        if let Some(memory) = actor.memory.iter_mut().find(|memory| {
            matches!(
                memory,
                crate::game::combat::state::monster::MonsterMemory::Nova { .. }
            )
        }) {
            *memory = crate::game::combat::state::monster::MonsterMemory::Nova { casts, active };
        } else {
            actor
                .memory
                .push(crate::game::combat::state::monster::MonsterMemory::Nova { casts, active });
        }
    } else if monster.is_some() {
        actor.memory.retain(|memory| {
            !matches!(
                memory,
                crate::game::combat::state::monster::MonsterMemory::Nova { .. }
            )
        });
    }
    if basic && actor.is_hero() {
        actor.next_attack = now + time::adjusted_ticks(1500, speed);
    }
    if let Some(interval) = monster_interval {
        actor.next_attack = now + interval;
    }
    if let Some(cooldown_end) = monster_cooldown {
        actor.cooldowns.insert(key.to_string(), cooldown_end);
    }
    let mut events = Vec::new();
    for instance in stealth {
        events.push(Event::Combat(CombatEvent::EffectRemoved {
            target: actor_id,
            instance,
            reason: EffectRemoval::Purged,
        }));
    }
    events.push(Event::Combat(CombatEvent::ActionStarted {
        actor: actor_id,
        action_id: id,
    }));
    events.push(Event::Scheduled {
        at: commit_tick,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::ActionCommitted {
            actor: actor_id,
            action_id: id,
        })),
    });
    events.push(Event::Scheduled {
        at: resolve_tick,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::ActionResolved {
            actor: actor_id,
            action_id: id,
        })),
    });
    Ok(events)
}

/// Schedule the next basic attack when the actor has a living target.
///
/// `earliest` is the first tick the event may run. Unlock uses the next tick so
/// the new action starts in the simulation phase; a target change may use the
/// current tick.
pub fn schedule_auto_attack(sim: &Sim, actor: i64, earliest: u64) -> Option<Event> {
    let actor_ref = sim.combat.actor(actor)?;
    if actor_ref.dead || actor_ref.hp <= 0 {
        return None;
    }
    let target = actor_ref.target?;
    Some(Event::Scheduled {
        at: actor_ref.next_attack.max(earliest),
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::AutoAttackDue {
            actor,
            target,
            generation: actor_ref.target_generation,
        })),
    })
}

/// Schedule the next monster decision. The target is read from the actor at
/// scheduling time; the handler rechecks it.
pub fn schedule_monster_think(sim: &Sim, actor: i64, earliest: u64) -> Option<Event> {
    let actor_ref = sim.combat.actor(actor)?;
    if actor_ref.dead || actor_ref.hp <= 0 || !actor_ref.is_monster() {
        return None;
    }
    Some(Event::Scheduled {
        at: earliest,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
            actor,
            target: actor_ref.target,
        })),
    })
}

/// Schedule the first maintenance pass and decision for a newly spawned
/// monster. The spawn handler returns these events after the actor is stored.
pub fn schedule_monster_spawn(sim: &Sim, actor: i64) -> Vec<Event> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Vec::new();
    };
    if actor_ref.dead || actor_ref.hp <= 0 || !actor_ref.is_monster() {
        return Vec::new();
    }
    vec![
        Event::Scheduled {
            at: sim.tick,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterUpdateDue { actor })),
        },
        Event::Scheduled {
            at: sim.tick,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterThinkDue {
                actor,
                target: actor_ref.target,
            })),
        },
    ]
}

pub fn handle_phase(sim: &mut Sim, action: AbilityAction, key: &str) -> Result<Vec<Event>> {
    let Some(phase) = action.phase.clone() else {
        return Ok(Vec::new());
    };
    let Some(state) = sim
        .combat
        .actor(action.actor)
        .and_then(|actor| actor.action.clone())
    else {
        return Ok(Vec::new());
    };
    if state.id != action.action_id || state.ability_key != key {
        return Ok(Vec::new());
    }
    let Some(plugin) = abilities::get(key) else {
        eprintln!("[combat] no ability plugin for {key}");
        return Ok(Vec::new());
    };
    let catalog = sim.catalogs.combat.clone();
    let ctx = AbilityCtx {
        world: &sim.combat,
        catalog: &catalog,
        actor: action.actor,
        target: state.target,
        action_id: state.id,
        ability_key: key,
        tier: state.tier,
        slot: state.slot,
        now: sim.tick,
    };

    match phase {
        AbilityPhase::BeforeResolve => {
            let setup = plugin.before_resolve(&ctx);
            let setup = match setup {
                Ok(events) => events,
                Err(reason) => {
                    eprintln!(
                        "[combat] before_resolve failed for {key} action {}: {reason}",
                        state.id
                    );
                    return Ok(vec![Event::Combat(CombatEvent::ActionInterrupted {
                        actor: action.actor,
                        action_id: state.id,
                        reason,
                    })]);
                }
            };
            let target = state.target.unwrap_or(action.actor);
            let hit = effects::TriggerHit::new(
                Trigger::SkillCast,
                action.actor,
                target,
                action.slot,
                state.id,
                key,
            );
            let passives = if action.slot == 0 {
                Vec::new()
            } else {
                effects::trigger_effects(&sim.combat, &catalog, &hit)
            };
            let mut events = setup;
            events.extend(passives);
            let mut next = action.clone();
            next.phase = Some(AbilityPhase::Resolve);
            if let Some(event) = AbilityEvent::for_key(key, next) {
                events.push(Event::Ability(event));
            }
            Ok(events)
        }
        AbilityPhase::Resolve => Ok(plugin.resolve(&ctx)),
        AbilityPhase::AfterHit(report) => Ok(plugin.after_hit(&ctx, &report)),
        AbilityPhase::OnKill(report) => Ok(plugin.on_kill(&ctx, &report)),
        AbilityPhase::AfterUse => {
            let mut events = plugin.after_use(&ctx);
            if action.slot != 0 {
                events.extend(effects::consume(
                    &mut sim.combat,
                    &catalog,
                    action.actor,
                    ConsumeTrigger::OnSkillCast,
                ));
            }
            Ok(events)
        }
    }
}

/// Apply the legacy interrupt rule: guards block the interrupt, an executing
/// action still commits its cooldown, a windup pays the five second penalty,
/// and the action leaves immediately with the matching presentation events.
pub fn interrupt(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    _reason: impl Into<String>,
) -> Vec<Event> {
    if effects::blocks_interrupt(&sim.combat, actor) {
        return Vec::new();
    }
    let Some(action) = sim.combat.actor(actor).and_then(|value| value.action.clone()) else {
        return Vec::new();
    };
    if action.id != action_id || action.resolved {
        return Vec::new();
    }
    let now = sim.tick;
    let reduction = sim
        .combat
        .actor(actor)
        .map_or(0, |value| value.cooldown_reduction());
    let executing = now >= action.commit_tick;
    let committed = action.committed;
    let cooldown_ms = sim
        .catalogs
        .combat
        .ability(&action.ability_key)
        .map_or(0, |definition| definition.cooldown_ms);
    let cooldown_end = if executing {
        action.commit_tick + time::cooldown_ticks(cooldown_ms, reduction)
    } else {
        now + time::cooldown_ticks(5000, reduction)
    };
    let gcd_end = action.commit_tick + time::gcd_ticks(500, reduction);
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        if executing {
            if !committed {
                actor_ref.gcd_until = gcd_end;
                if action.slot != 0 {
                    actor_ref
                        .cooldowns
                        .insert(action.ability_key.clone(), cooldown_end);
                }
            }
        } else if action.slot != 0 {
            actor_ref
                .cooldowns
                .insert(action.ability_key.clone(), cooldown_end);
        }
        actor_ref.action = None;
        actor_ref.message = "Interrupted".to_string();
    }
    crate::events::presentation::push(
        sim,
        Some(actor),
        "interrupted",
        actor,
        0,
        &action.ability_key,
        0,
    );
    crate::events::presentation::push(
        sim,
        Some(actor),
        "cancel",
        actor,
        0,
        &action.ability_key,
        0,
    );
    Vec::new()
}

/// Range check shared by actions and the hero turn. It adds the same body
/// radius as the old `inRange` and requires a clear line of sight.
pub fn target_in_range(sim: &Sim, actor: i64, target: i64, range: f64) -> bool {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_ref) = sim.combat.actor(target) else {
        return false;
    };
    if target_ref.dead
        || target_ref.hp <= 0
        || target_ref.has_tag(&sim.catalogs.combat, "stealth")
    {
        return false;
    }
    let radius = if actor_ref.is_monster() {
        actor_ref.radius
    } else {
        target_ref.radius
    };
    if !geometry::in_range_of(actor_ref.point, target_ref.point, radius, range) {
        return false;
    }
    match (actor_ref.point, target_ref.point, actor_ref.region.as_deref()) {
        (Some(from), Some(to), Some(region)) => sim.world.clear(region, from, to),
        _ => true,
    }
}

/// A helper for handlers that need to read the running action.
pub fn current_action(sim: &Sim, actor: i64) -> Option<ActionState> {
    sim.combat
        .actor(actor)
        .and_then(|actor| actor.action.clone())
}

/// The target of the running action, if any.
pub fn current_target(sim: &Sim, actor: i64) -> Option<i64> {
    sim.combat
        .actor(actor)
        .and_then(|actor| actor.action.as_ref())
        .and_then(|action| action.target)
}

/// An empty action is used by the admin and scenario code when it needs to
/// drive a plugin without a player command.
pub fn synthetic(
    id: u64,
    actor: i64,
    ability_key: &str,
    tier: i32,
    target: Option<i64>,
) -> ActionState {
    ActionState::new(
        id,
        actor,
        crate::game::combat::state::action::ActionSource::Admin,
        0,
        ability_key.to_string(),
        tier,
        target,
        0,
        0,
        0,
        0,
        0,
    )
}
