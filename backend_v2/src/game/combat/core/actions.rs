//! Dispatch one per-tier ability event phase to its plugin.
//!
//! The generated event enum routes every tier to this module. The plugin gets
//! a read-only `AbilityCtx` and returns events. This module applies no combat
//! math itself.

use anyhow::Result;

use crate::content::combat::{AbilityDef, ConsumeTrigger, Trigger};
use crate::events::event::{Event, Phase};
use crate::events::{AbilityAction, AbilityEvent, CombatEvent, MovementEvent};
use crate::game::combat::abilities;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::core::effects;
use crate::game::combat::core::{geometry, time};
use crate::game::combat::monsters;
use crate::game::combat::state::action::{AbilityPhase, ActionSource, ActionState};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::EffectRemoval;
use crate::sim::state::Sim;

/// The cast Java keeps in `Hero.cast`. A resolved instant action can sit in
/// `action` while its windup is held in `suspended_action`; Java never stores
/// the instant in `Hero.cast`, so callers that emulate `h.cast` must read the
/// suspended windup while the instant's unlock is pending.
pub fn cast_action(actor: &Combatant) -> Option<&ActionState> {
    let action = actor.action.as_ref()?;
    if action.resolved || action.interrupted {
        actor.suspended_action.as_deref()
    } else {
        Some(action)
    }
}

/// The hero gear skill cast that Java tracks with `CombatState.hasActiveCast`.
/// A basic attack and the execution tail after the cast bar are not active casts.
pub fn active_cast(actor: &Combatant, now: u64) -> Option<&ActionState> {
    let action = cast_action(actor)?;
    (actor.is_hero()
        && action.slot != 0
        && !action.resolved
        && !action.interrupted
        && !action.committed
        && action.commit_tick > action.started_tick
        && now < action.commit_tick)
        .then_some(action)
}

/// The execution window that Java tracks with `CombatState.isExecuting`.
/// A cast before its commit tick is not executing and can be retargeted.
pub fn executing(actor: &Combatant, now: u64) -> bool {
    actor.action.as_ref().is_some_and(|action| {
        !action.resolved
            && !action.interrupted
            && action.commit_tick <= now
            && now < action.resolve_tick
    })
}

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
    start_inner(sim, actor_id, source, slot, key, target, false)
}

/// Start a targeted action after cancelling work cleared the selection.
///
/// Java keeps a zero victim when `Battle.use` cancels gathering work while a
/// target was selected. The cast is stored normally and cancels when it
/// resolves because the victim no longer exists.
pub fn start_with_lost_target(
    sim: &mut Sim,
    actor_id: i64,
    source: ActionSource,
    slot: u8,
    key: &str,
) -> Result<Vec<Event>, String> {
    start_inner(sim, actor_id, source, slot, key, None, true)
}

fn start_inner(
    sim: &mut Sim,
    actor_id: i64,
    source: ActionSource,
    slot: u8,
    key: &str,
    target: Option<i64>,
    allow_missing_target: bool,
) -> Result<Vec<Event>, String> {
    let now = sim.tick;
    if sim
        .combat
        .actor(actor_id)
        .is_some_and(|actor| actor.is_hero() && now < actor.duel_ready)
    {
        return Err(String::new());
    }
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
    if let Some(action) = cast_action(actor) {
        if actor.is_monster() || now >= action.commit_tick {
            return Err("Action in progress".to_string());
        }
        let instant = time::adjusted_ticks_for(actor, definition.cast_time_ms) == 0
            && time::adjusted_ticks_for(actor, definition.execution_time_ms) == 0;
        if slot == 0 || !instant {
            return Err(String::new());
        }
    }
    let catalog = &sim.catalogs.combat;
    if actor.controlled(catalog) {
        return Err(String::new());
    }
    if slot > 0 && actor.is_hero() && actor.silenced(catalog) {
        return Err("Silenced".to_string());
    }
    if now < actor.gcd_until {
        return Err(if slot == 0 {
            String::new()
        } else {
            "Ability is not ready".to_string()
        });
    }
    let item_ready = actor
        .item_uids
        .get(&slot)
        .and_then(|uid| actor.item_cooldowns.get(uid))
        .copied()
        .unwrap_or(0);
    if slot > 0 && item_ready > now {
        return Err("Ability is not ready".to_string());
    }
    let basic = slot == 0;
    if basic && now < actor.next_attack {
        return Err(String::new());
    }
    if crate::game::models::combat::base_key(key) == "shoes_blink" && actor.rooted(catalog) {
        return Err("Rooted".to_string());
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
        match target {
            Some(target) => {
                if target == actor_id || !sim.combat.hostile(actor_id, target) {
                    return Err("Target cannot be attacked".to_string());
                }
                sim.combat
                    .actor(target)
                    .ok_or_else(|| "Target cannot be attacked".to_string())?;
                if range > 0.0 && !target_in_range(sim, actor_id, target, range) {
                    return Err("Target out of range".to_string());
                }
                Some(target)
            }
            None if allow_missing_target => None,
            None => return Err("Select a target in clear range".to_string()),
        }
    } else {
        None
    };
    let speed = actor.combat_speed();
    let target_generation = actor.target_generation;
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
    let duration = windup + execution;
    // Java commits a zero-windup action inside `use` and resolves a
    // zero-duration action synchronously. Every other phase is checked in
    // `Battle.turn`, which runs only on five-tick battle steps.
    let commit_at = if windup == 0 {
        now
    } else {
        time::step_ceiling(commit_tick)
    };
    let resolve_at = if duration == 0 {
        now
    } else {
        time::step_ceiling(resolve_tick)
    };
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
    let replace_resolved = actor
        .action
        .as_ref()
        .is_some_and(|action| action.resolved || action.interrupted);
    if replace_resolved {
        actor.action = Some(state);
    } else {
        if actor.action.is_some() {
            actor.suspended_action = actor.action.take().map(Box::new);
        }
        actor.action = Some(state);
    }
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
    let mut events = take_stealth(sim, actor_id);
    events.push(Event::Combat(CombatEvent::ActionStarted {
        actor: actor_id,
        action_id: id,
    }));
    let committed = Event::Combat(CombatEvent::ActionCommitted {
        actor: actor_id,
        action_id: id,
    });
    if commit_at == now {
        events.push(committed);
    } else {
        events.push(crate::events::scheduled_turn(
            sim,
            actor_id,
            commit_at,
            Phase::Simulation,
            committed,
        ));
    }
    let resolved = if monster.is_some() {
        CombatEvent::MonsterActionResolved {
            actor: actor_id,
            action_id: id,
        }
    } else {
        CombatEvent::ActionResolved {
            actor: actor_id,
            action_id: id,
        }
    };
    if resolve_at == now {
        events.push(Event::Combat(resolved));
    } else {
        events.push(crate::events::scheduled_turn(
            sim,
            actor_id,
            resolve_at,
            Phase::Simulation,
            Event::Combat(resolved),
        ));
    }
    Ok(events)
}

/// Schedule one requested basic attack or retry its approach on a battle step.
pub fn schedule_auto_attack(sim: &Sim, actor: i64, earliest: u64) -> Option<Event> {
    let actor_ref = sim.combat.actor(actor)?;
    if actor_ref.dead || actor_ref.hp <= 0 {
        return None;
    }
    let target = actor_ref.target?;
    Some(crate::events::scheduled_turn(
        sim,
        actor,
        time::step_ceiling(earliest),
        Phase::Simulation,
        Event::Combat(CombatEvent::AutoAttackDue {
            actor,
            target,
            generation: actor_ref.target_generation,
        }),
    ))
}

/// Schedule the next monster decision. The target is read from the actor at
/// scheduling time; the handler rechecks it.
pub fn schedule_monster_think(sim: &mut Sim, actor: i64, earliest: u64) -> Option<Event> {
    let target = {
        let actor_ref = sim.combat.actor(actor)?;
        if actor_ref.dead || actor_ref.hp <= 0 || !actor_ref.is_monster() {
            return None;
        }
        actor_ref.target
    };
    Some(crate::events::schedule_monster_think(
        sim, actor, earliest, target,
    ))
}

/// Schedule the first maintenance pass and decision for a newly spawned
/// monster. The spawn handler returns these events after the actor is stored.
pub fn schedule_monster_spawn(sim: &mut Sim, actor: i64) -> Vec<Event> {
    let Some((raid, target)) = sim.combat.actor(actor).and_then(|actor_ref| {
        if actor_ref.dead || actor_ref.hp <= 0 || !actor_ref.is_monster() {
            return None;
        }
        Some((
            actor_ref
                .species()
                .is_some_and(crate::game::combat::raid::DragonRaid::handles),
            actor_ref.target,
        ))
    }) else {
        return Vec::new();
    };
    let mut events = Vec::new();
    if !raid {
        events.push(crate::events::scheduled_turn(
            sim,
            actor,
            sim.tick,
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterHeartbeatDue { actor }),
        ));
        events.push(crate::events::scheduled_turn(
            sim,
            actor,
            sim.tick,
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterRegenDue { actor }),
        ));
    }
    events.push(crate::events::schedule_monster_think(
        sim, actor, sim.tick, target,
    ));
    events
}

/// Consume the actor effects that Java removes when an action starts or
/// finishes its cast. Target `ON_SKILL_CAST` effects are consumed separately
/// when a cast completes, and weapon triggers are separate because Blood Rush
/// consumes them only after it arrives.
pub fn consume_ability_start_triggers(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    slot: u8,
    target: Option<i64>,
    key: &str,
) -> Vec<Event> {
    let catalog = sim.catalogs.combat.clone();
    let mut events = Vec::new();
    events.extend(effects::consume_action_start(
        &mut sim.combat,
        &catalog,
        actor,
    ));
    let hit = effects::TriggerHit::new(
        Trigger::SkillCast,
        actor,
        target.unwrap_or(actor),
        slot,
        action_id,
        key,
    );
    if slot == 1 {
        events.extend(effects::trigger_effects(&sim.combat, &catalog, &hit));
    }
    events
}

/// Consume the actor's attack or weapon skill trigger. Movement skills call
/// this after arrival; other skills call it at resolve.
pub fn consume_ability_weapon_trigger(
    sim: &mut Sim,
    actor: i64,
    slot: u8,
    key: &str,
) -> Vec<Event> {
    let catalog = sim.catalogs.combat.clone();
    let monster = sim
        .combat
        .actor(actor)
        .is_some_and(|actor| actor.is_monster());
    let trigger = if slot == 0 {
        Some(ConsumeTrigger::OnAttack)
    } else if monster || abilities::consumes_weapon_skill_trigger(key) {
        Some(ConsumeTrigger::OnWeaponSkill)
    } else {
        None
    };
    let Some(trigger) = trigger else {
        return Vec::new();
    };
    effects::consume_except(
        &mut sim.combat,
        &catalog,
        actor,
        trigger,
        abilities::preserved_trigger_effects(key),
    )
}

/// Consume the target's `ON_SKILL_CAST` effects when a cast-time skill
/// completes. Java checks this in `SkillCastCompletedEvent`, so instant skills
/// and attack execution do not consume them.
pub fn consume_target_skill_cast(sim: &mut Sim, actor: i64, action: &ActionState) -> Vec<Event> {
    if action.slot == 0 {
        return Vec::new();
    }
    let Some(definition) = sim.catalogs.combat.ability(&action.ability_key).cloned() else {
        return Vec::new();
    };
    if definition.cast_time_ms <= 0
        || sim
            .combat
            .actor(actor)
            .is_none_or(|actor| actor.dead || actor.hp <= 0 || actor.is_monster())
    {
        return Vec::new();
    }
    let target = action
        .target
        .or_else(|| (definition.targeting == "self").then_some(actor));
    let Some(target) = target else {
        return Vec::new();
    };
    if !sim
        .combat
        .actor(target)
        .is_some_and(|target| !target.dead && target.hp > 0)
    {
        return Vec::new();
    }
    if target != actor {
        if !target_in_range(sim, actor, target, landing_range(&definition, action)) {
            return Vec::new();
        }
    }
    let catalog = sim.catalogs.combat.clone();
    effects::consume(
        &mut sim.combat,
        &catalog,
        target,
        ConsumeTrigger::OnSkillCast,
    )
}

/// Run the skill-cast and weapon-trigger effects around one action resolve.
pub fn consume_ability_triggers(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    slot: u8,
    target: Option<i64>,
    key: &str,
) -> Vec<Event> {
    let mut events = consume_ability_start_triggers(sim, actor, action_id, slot, target, key);
    events.extend(consume_ability_weapon_trigger(sim, actor, slot, key));
    events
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
    if matches!(phase, AbilityPhase::Resolve) {
        let target = state.target.unwrap_or(0);
        let species = sim
            .combat
            .actor(action.actor)
            .and_then(|actor| actor.species().map(str::to_string));
        let definition = species
            .as_deref()
            .and_then(|species| sim.catalogs.combat.monster(species))
            .cloned();
        if let (Some(species), Some(definition)) = (species.as_deref(), definition.as_ref()) {
            let nova = sim
                .combat
                .actor(action.actor)
                .is_some_and(|actor| actor.nova_active());
            let area = !definition.area_event.is_empty();
            let close = nova
                || area
                || (target != 0
                    && sim.combat.actor(action.actor).is_some_and(|actor| {
                        actor.target == Some(target)
                            && sim.combat.actor(target).is_some_and(|target_ref| {
                                target_ref.hp > 0
                                    && !target_ref.dead
                                    && monsters::within_reach(
                                        &sim.world,
                                        actor,
                                        target_ref,
                                        definition.reach,
                                    )
                            })
                    }));
            if close {
                let (kind, key) = if nova {
                    (
                        "monster_impact",
                        monsters::cast_key(species, Some(definition), key, state.slot, true),
                    )
                } else if area {
                    (definition.area_event.as_str(), species.to_string())
                } else {
                    ("monster_impact", species.to_string())
                };
                crate::events::presentation::push(
                    sim,
                    Some(action.actor),
                    kind,
                    action.actor,
                    target,
                    &key,
                    sim.tick as i64,
                );
            }
        } else {
            crate::events::presentation::push(
                sim,
                Some(action.actor),
                "resolve",
                action.actor,
                target,
                key,
                0,
            );
        }
    }
    let catalog = sim.catalogs.combat.clone();
    let ctx = AbilityCtx {
        world: &sim.combat,
        navigation: &sim.world,
        catalog: &catalog,
        actor: action.actor,
        target: state.target,
        action_id: state.id,
        ability_key: key,
        tier: state.tier,
        slot: state.slot,
        now: sim.tick,
        incoming: None,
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
                    if let Some(actor_ref) = sim.combat.actor_mut(action.actor) {
                        actor_ref.message = reason;
                    }
                    return Ok(vec![Event::Combat(CombatEvent::ActionCancelled {
                        actor: action.actor,
                        action_id: state.id,
                    })]);
                }
            };
            if !setup.is_empty() {
                if setup.iter().any(defers_setup) {
                    let mut events = consume_ability_start_triggers(
                        sim,
                        action.actor,
                        state.id,
                        action.slot,
                        state.target,
                        key,
                    );
                    events.extend(setup);
                    return Ok(events);
                }
                let mut events = setup;
                events.push(Event::Combat(CombatEvent::AbilitySetupFinished {
                    actor: action.actor,
                    action_id: state.id,
                    key: key.to_string(),
                }));
                return Ok(events);
            }
            let mut events = setup;
            events.extend(consume_ability_triggers(
                sim,
                action.actor,
                state.id,
                action.slot,
                state.target,
                key,
            ));
            let mut next = action.clone();
            next.phase = Some(AbilityPhase::Resolve);
            if let Some(event) = AbilityEvent::for_key(key, next) {
                events.push(Event::Ability(event));
            }
            Ok(events)
        }
        AbilityPhase::Resolve => Ok(plugin.resolve(&ctx)),
        AbilityPhase::AfterHit(report) => {
            let target_ctx = AbilityCtx {
                target: Some(report.target),
                ..ctx
            };
            Ok(plugin.after_hit(&target_ctx, &report))
        }
        AbilityPhase::OnKill(report) => {
            let target_ctx = AbilityCtx {
                target: Some(report.target),
                ..ctx
            };
            Ok(plugin.on_kill(&target_ctx, &report))
        }
        AbilityPhase::AfterUse => {
            if let Some(active) = sim
                .combat
                .actor(action.actor)
                .and_then(|actor| actor.action.as_ref())
                && active.id == state.id
                && sim.tick < active.end_tick
            {
                let mut next = action;
                next.phase = Some(AbilityPhase::AfterUse);
                if let Some(event) = AbilityEvent::for_key(key, next) {
                    return Ok(vec![Event::Scheduled {
                        at: active.end_tick,
                        phase: Phase::Cleanup,
                        event: Box::new(Event::Ability(event)),
                    }]);
                }
            }
            Ok(plugin.after_use(&ctx))
        }
    }
}

fn defers_setup(event: &Event) -> bool {
    matches!(
        event,
        Event::Movement(
            MovementEvent::AdvanceRequested { .. } | MovementEvent::ChargeRequested { .. }
        )
    )
}

/// An executing action still commits its cooldown, a windup pays the five
/// second penalty, and the action leaves immediately with presentation events.
pub fn interrupt(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    _reason: impl Into<String>,
) -> Vec<Event> {
    let Some(action) = sim.combat.actor(actor).and_then(cast_action).cloned() else {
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
        let item_uid = actor_ref.item_uids.get(&action.slot).copied();
        if executing {
            if !committed {
                actor_ref.gcd_until = gcd_end;
                if action.slot != 0
                    && let Some(uid) = item_uid
                {
                    actor_ref.item_cooldowns.insert(uid, cooldown_end);
                }
            }
        } else if let Some(uid) = item_uid {
            let cooldown = actor_ref.item_cooldowns.entry(uid).or_insert(0);
            *cooldown = (*cooldown).max(cooldown_end);
        }
        actor_ref.action = None;
        actor_ref.suspended_action = None;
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
    crate::events::presentation::push(sim, Some(actor), "cancel", actor, 0, &action.ability_key, 0);
    Vec::new()
}

/// Remove stealth inside the command, as Java does when a target is selected
/// or a cast starts. Return the removal side effects for the caller to queue.
pub fn take_stealth(sim: &mut Sim, actor: i64) -> Vec<Event> {
    let instances: Vec<_> = sim
        .combat
        .actor(actor)
        .map(|actor_ref| {
            actor_ref
                .effects
                .entries()
                .iter()
                .filter(|effect| effect.effect_id == "stealth")
                .map(|effect| effect.id)
                .collect()
        })
        .unwrap_or_default();
    let catalog = sim.catalogs.combat.clone();
    let mut events = Vec::new();
    for instance in instances {
        events.extend(effects::remove(
            &mut sim.combat,
            &catalog,
            actor,
            instance,
            EffectRemoval::Purged,
        ));
    }
    events
}

/// The point automatic movement heads for, matching Java `Battle.anchor`.
/// A hero uses the current movement anchor. A monster uses the nearest
/// navigation node within seven and a half metres at half a metre tolerance.
pub fn target_anchor(sim: &Sim, target: i64) -> Option<crate::game::models::nav::Point> {
    let target_ref = sim.combat.actor(target)?;
    if target_ref.is_hero() {
        return sim.world.anchor(target).or(target_ref.point);
    }
    let point = target_ref.point?;
    let Some(region) = target_ref.region.as_deref() else {
        return Some(point);
    };
    let Some(map) = sim.world.map(region) else {
        return Some(point);
    };
    let index = map.nearest(point, 750, 500);
    (index >= 0).then(|| map.point(index)).or(Some(point))
}

/// Java `Battle.location(Unit)`: heroes read the authoritative world position,
/// monsters keep the point copied during the population sync.
pub fn combat_position(sim: &Sim, id: i64) -> Option<crate::game::models::nav::Point> {
    let actor = sim.combat.actor(id)?;
    if actor.is_hero() {
        return sim
            .world
            .snapshot(id)
            .map(|snapshot| snapshot.position)
            .or(actor.point);
    }
    actor.point
}

/// Java `Battle.inspectable`: a distinct living, visible target within thirty
/// metres. Social inspect uses this outside combat, so it has no hostility or
/// line-of-sight check.
pub fn inspectable(sim: &Sim, actor: i64, target: i64) -> bool {
    if target == 0 || target == actor {
        return false;
    }
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_ref) = sim.combat.actor(target) else {
        return false;
    };
    if target_ref.dead || target_ref.hp <= 0 {
        return false;
    }
    if actor_ref.spectating || target_ref.spectating {
        return false;
    }
    if actor_ref.arena_match.is_some() || target_ref.arena_match.is_some() {
        if actor_ref.arena_match != target_ref.arena_match {
            return false;
        }
    } else if actor_ref.region.is_some()
        && target_ref.region.is_some()
        && actor_ref.region != target_ref.region
    {
        return false;
    }
    match (combat_position(sim, actor), combat_position(sim, target)) {
        (Some(from), Some(to)) => geometry::distance(from, to) <= 30.0,
        _ => false,
    }
}

/// Range check shared by actions and the hero turn. It adds the target body
/// radius as the old `inRange` and requires a clear line of sight.
/// Metres per second a target may run without escaping a swing that started
/// in range: walking speed with the bonus of good boots.
const RUNNER_SPEED: f64 = 4.8;

/// How far away the target may be when a started action lands. Running alone
/// does not outrun it, but a dash, a blink or cover does. A cast time does not
/// count, because walking out of a slow cast is meant to work.
pub fn landing_range(definition: &AbilityDef, action: &ActionState) -> f64 {
    let resolve = if definition.resolve_range > 0 {
        f64::from(definition.resolve_range)
    } else {
        10.0
    };
    let execution = action.resolve_tick.saturating_sub(action.commit_tick) as f64
        * time::TICK_MS as f64
        / 1000.0;
    // Actions land on battle steps, up to 50 ms after their execution time.
    let run = RUNNER_SPEED * (execution + 0.05);
    resolve.max(f64::from(definition.trigger_range) + run)
}

pub fn target_in_range(sim: &Sim, actor: i64, target: i64, range: f64) -> bool {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_ref) = sim.combat.actor(target) else {
        return false;
    };
    if target_ref.dead || target_ref.hp <= 0 {
        return false;
    }
    if actor_ref.spectating || target_ref.spectating {
        return false;
    }
    if actor_ref.arena_match.is_some() || target_ref.arena_match.is_some() {
        if actor_ref.arena_match != target_ref.arena_match {
            return false;
        }
    } else if actor_ref.region.is_some()
        && target_ref.region.is_some()
        && actor_ref.region != target_ref.region
    {
        return false;
    }
    if target_ref.is_hero() && !sim.combat.hostile(actor, target) {
        return false;
    }
    // A monster can stop between grid nodes. Match its AI and impact checks:
    // measure from its body edge, but trace sight between navigation anchors.
    if actor_ref.is_monster() {
        return monsters::within_reach(&sim.world, actor_ref, target_ref, range);
    }
    let actor_point = combat_position(sim, actor);
    let target_point = combat_position(sim, target);
    if !geometry::in_range_of(actor_point, target_point, target_ref.radius, range) {
        return false;
    }
    let Some(region) = actor_ref.region.as_deref() else {
        return true;
    };
    let from = sim.world.anchor(actor).or(actor_ref.point);
    let to = target_anchor(sim, target).or(target_ref.point);
    match (from, to) {
        (Some(from), Some(to)) => sim.world.clear(region, from, to),
        _ => false,
    }
}

/// Blood Rush compares raw horizontal world positions at 1.5 tiles. Java adds
/// no target radius and does not check height or line of sight.
pub fn target_in_charge_range(sim: &Sim, actor: i64, target: i64, range: f64) -> bool {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return false;
    };
    let Some(target_ref) = sim.combat.actor(target) else {
        return false;
    };
    if target_ref.dead || target_ref.hp <= 0 {
        return false;
    }
    if actor_ref.spectating || target_ref.spectating {
        return false;
    }
    if actor_ref.arena_match.is_some() || target_ref.arena_match.is_some() {
        if actor_ref.arena_match != target_ref.arena_match {
            return false;
        }
    } else if actor_ref.region.is_some()
        && target_ref.region.is_some()
        && actor_ref.region != target_ref.region
    {
        return false;
    }
    if target_ref.is_hero() && !sim.combat.hostile(actor, target) {
        return false;
    }
    let (Some(actor_point), Some(target_point)) =
        (combat_position(sim, actor), combat_position(sim, target))
    else {
        return false;
    };
    geometry::horizontal_distance(actor_point, target_point) <= range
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
