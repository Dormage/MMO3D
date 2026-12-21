use anyhow::Result;

use crate::events::{CombatEvent, presentation};
use crate::events::event::{Event, Phase};
use crate::game::combat::core::actions;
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
    if !actor_ref.is_monster() {
        let equipped = actor_ref
            .abilities
            .get(&state.slot)
            .is_some_and(|key| key == &state.ability_key);
        if !equipped {
            return Ok(cancel(actor, action_id, state.end_tick.max(sim.tick)));
        }
        if let (Some(target), Some(definition)) = (
            state.target,
            sim.catalogs.combat.ability(&state.ability_key),
        ) && definition.trigger_range > 0
        {
            if actor_ref.target != Some(target) || !sim.combat.hostile(actor, target) {
                return Ok(cancel(actor, action_id, state.end_tick.max(sim.tick)));
            }
            let range = if definition.resolve_range > 0 {
                f64::from(definition.resolve_range)
            } else {
                10.0
            };
            if !actions::target_in_range(sim, actor, target, range) {
                return Ok(cancel(actor, action_id, state.end_tick.max(sim.tick)));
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
    let mut events = Vec::new();
    if let Some(before) = action_common::ability_event(&state, AbilityPhase::BeforeResolve) {
        events.push(before);
    }
    let end = state.end_tick.max(sim.tick);
    if let Some(cleanup) = action_common::ability_event(&state, AbilityPhase::AfterUse) {
        events.push(Event::Scheduled {
            at: end,
            phase: Phase::Cleanup,
            event: Box::new(cleanup),
        });
    }
    events.push(Event::Scheduled {
        at: end,
        phase: Phase::Unlock,
        event: Box::new(Event::Combat(CombatEvent::ActionUnlocked {
            actor,
            action_id,
        })),
    });
    Ok(events)
}

fn cancel(actor: i64, action_id: u64, at: u64) -> Vec<Event> {
    vec![
        Event::Combat(CombatEvent::ActionCancelled { actor, action_id }),
        Event::Scheduled {
            at,
            phase: Phase::Unlock,
            event: Box::new(Event::Combat(CombatEvent::ActionUnlocked { actor, action_id })),
        },
    ]
}
