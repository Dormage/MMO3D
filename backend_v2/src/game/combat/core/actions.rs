//! Dispatch one per-tier ability event phase to its plugin.
//!
//! The generated event enum routes every tier to this module. The plugin gets
//! a read-only `AbilityCtx` and returns events. This module applies no combat
//! math itself.

use anyhow::Result;

use crate::content::combat::Trigger;
use crate::events::event::{Event, Phase};
use crate::events::{AbilityAction, AbilityEvent, CombatEvent};
use crate::game::combat::abilities;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::core::effects;
use crate::game::combat::state::action::{AbilityPhase, ActionState};
use crate::sim::state::Sim;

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
            let passives = effects::trigger_effects(&sim.combat, &catalog, &hit);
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
        AbilityPhase::AfterUse => Ok(plugin.after_use(&ctx)),
    }
}

/// Clear the displayed action and schedule the unlock event.
pub fn interrupt(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    _reason: impl Into<String>,
) -> Vec<Event> {
    let Some(combatant) = sim.combat.actor_mut(actor) else {
        return Vec::new();
    };
    let Some(action) = combatant.action.as_mut() else {
        return Vec::new();
    };
    if action.id != action_id {
        return Vec::new();
    }
    action.interrupted = true;
    let end = action.end_tick.max(sim.tick);
    vec![Event::Scheduled {
        at: end,
        phase: Phase::Unlock,
        event: Box::new(Event::Combat(CombatEvent::ActionUnlocked {
            actor,
            action_id,
        })),
    }]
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
