use anyhow::Result;

use crate::events::{CombatEvent, presentation};
use crate::events::event::{Event, Phase};
use crate::game::combat::core::{actions, geometry};
use crate::game::combat::state::action::AbilityPhase;
use crate::sim::state::Sim;

use super::action_common;

pub(super) fn handle(sim: &mut Sim, actor: i64, action_id: u64) -> Result<Vec<Event>> {
    let Some(state) = actions::current_action(sim, actor) else {
        return Ok(Vec::new());
    };
    if state.id != action_id || state.interrupted {
        return Ok(Vec::new());
    }
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if !actor_ref.is_monster()
        && let Some(target) = state.target
    {
        if actor_ref.target != Some(target) {
            return Ok(vec![Event::Combat(CombatEvent::ActionCancelled {
                actor,
                action_id,
            })]);
        }
        if !sim.combat.hostile(actor, target) {
            return Ok(vec![Event::Combat(CombatEvent::ActionCancelled {
                actor,
                action_id,
            })]);
        }
        if let Some(definition) = sim.catalogs.combat.ability(&state.ability_key)
            && definition.resolve_range > 0
        {
            let Some(target_ref) = sim.combat.actor(target) else {
                return Ok(vec![Event::Combat(CombatEvent::ActionCancelled {
                    actor,
                    action_id,
                })]);
            };
            let Some(point) = actor_ref.point else {
                return Ok(vec![Event::Combat(CombatEvent::ActionCancelled {
                    actor,
                    action_id,
                })]);
            };
            if !geometry::in_range_of(
                Some(point),
                target_ref.point,
                target_ref.radius,
                f64::from(definition.resolve_range),
            ) {
                return Ok(vec![Event::Combat(CombatEvent::ActionCancelled {
                    actor,
                    action_id,
                })]);
            }
        }
    }
    let monster = actor_ref.is_monster();
    let species = actor_ref.species().unwrap_or_default().to_string();
    let target = state.target.unwrap_or(0);
    if monster {
        presentation::push(
            sim,
            Some(actor),
            "monster_impact",
            actor,
            target,
            &species,
            sim.tick as i64,
        );
    } else {
        presentation::push(
            sim,
            Some(actor),
            "resolve",
            actor,
            target,
            &state.ability_key,
            0,
        );
    }
    if let Some(actor_mut) = sim.combat.actor_mut(actor)
        && let Some(action) = actor_mut.action.as_mut()
    {
        action.committed = true;
        action.resolved = true;
    }
    let Some(before) = action_common::ability_event(&state, AbilityPhase::BeforeResolve) else {
        return Ok(Vec::new());
    };
    let mut events = vec![before];
    let end = state.end_tick.max(sim.tick);
    if let Some(cleanup) = action_common::ability_event(&state, AbilityPhase::AfterUse) {
        events.push(Event::Scheduled {
            at: end,
            phase: Phase::Cleanup,
            event: Box::new(cleanup),
        });
        events.push(Event::Scheduled {
            at: end,
            phase: Phase::Unlock,
            event: Box::new(Event::Combat(CombatEvent::ActionUnlocked {
                actor,
                action_id,
            })),
        });
    }
    Ok(events)
}
