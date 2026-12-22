use anyhow::Result;

use crate::events::CombatEvent;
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
    if actor_ref.is_monster() && !super::common::battle_active(sim, actor_ref) {
        return Ok(vec![Event::Scheduled {
            at: super::common::next_battle_step(sim),
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::MonsterActionResolved {
                actor,
                action_id,
            })),
        }]);
    }
    if actor_ref.dead || actor_ref.hp <= 0 {
        if let Some(actor_mut) = sim.combat.actor_mut(actor) {
            actor_mut.action = None;
            actor_mut.suspended_action = None;
        }
        return Ok(Vec::new());
    }
    if actor_ref.is_monster() && actor_ref.stunned() {
        if let Some(actor_mut) = sim.combat.actor_mut(actor) {
            actor_mut.action = None;
            actor_mut.suspended_action = None;
        }
        return Ok(Vec::new());
    }
    if !actor_ref.is_monster() {
        let equipped = actor_ref
            .abilities
            .get(&state.slot)
            .is_some_and(|key| key == &state.ability_key);
        if !equipped {
            return Ok(cancel(actor, action_id, state.end_tick.max(sim.tick)));
        }
        if let Some(definition) = sim.catalogs.combat.ability(&state.ability_key)
            && definition.trigger_range > 0
        {
            let Some(target) = state.target else {
                return Ok(cancel(actor, action_id, state.end_tick.max(sim.tick)));
            };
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
            event: Box::new(Event::Combat(CombatEvent::ActionUnlocked {
                actor,
                action_id,
            })),
        },
    ]
}
