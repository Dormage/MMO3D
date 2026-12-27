//! Combat cleanup shared by event handlers and arena transitions.

use crate::events::{CombatEvent, DuelOutcome, Event, presentation};
use crate::game::combat::core::{actions, effects};
use crate::game::models::movement::MovementOwner;
use crate::game::services::gathering;
use crate::sim::state::Sim;

/// Radius of the duel area in metres, around the midpoint of the two heroes.
pub const DUEL_RADIUS: f64 = 50.0;

/// Java `Battle.cancel`: drop the cast, pending skill, target, and inspection,
/// and stop automatic pursuit. The actor stays committed to a manual move.
pub fn cancel(sim: &mut Sim, actor: i64) -> Vec<Event> {
    if sim.combat.actor(actor).is_none() {
        return Vec::new();
    }
    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    let cancel_key = sim
        .combat
        .actor(actor)
        .and_then(actions::cast_action)
        .map(|action| action.ability_key.clone());
    let events = Vec::new();
    if let Some(key) = cancel_key {
        presentation::push(sim, Some(actor), "cancel", actor, 0, &key, 0);
    }
    gathering::release_work(sim, actor);
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.action = None;
        actor_ref.suspended_action = None;
        actor_ref.pending_skill = None;
        actor_ref.inspected = None;
        if actor_ref.target.take().is_some() {
            actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
        }
    }
    if owner == Some(MovementOwner::CombatChase) {
        sim.world.stop(actor, sim.tick as i64);
    }
    events
}

/// Java `Battle.cancel` while an action is already resolving: clear the target,
/// inspection, pending skill, gathering work, and any held windup. The current
/// resolved action stays on the actor so its AfterUse still consumes disrupt.
pub fn cancel_selection(sim: &mut Sim, actor: i64) -> Vec<Event> {
    if sim.combat.actor(actor).is_none() {
        return Vec::new();
    }
    let owner = sim.world.snapshot(actor).map(|snapshot| snapshot.owner);
    let cancel_key = sim
        .combat
        .actor(actor)
        .and_then(actions::cast_action)
        .map(|action| action.ability_key.clone());
    if let Some(key) = cancel_key {
        presentation::push(sim, Some(actor), "cancel", actor, 0, &key, 0);
    }
    gathering::release_work(sim, actor);
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.suspended_action = None;
        actor_ref.pending_skill = None;
        actor_ref.inspected = None;
        if actor_ref.target.take().is_some() {
            actor_ref.target_generation = actor_ref.target_generation.saturating_add(1);
        }
    }
    if owner == Some(MovementOwner::CombatChase) {
        sim.world.stop(actor, sim.tick as i64);
    }
    Vec::new()
}

/// Java `Battle.endDuel`: end the duel for both sides, clear their combat
/// effects, and restore the duel fields. Both sides return to the health they
/// had before the duel. Cooldowns keep running, so a duel cannot refresh skills.
pub fn end_duel(sim: &mut Sim, actor: i64, outcome: DuelOutcome) -> Vec<Event> {
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Vec::new();
    };
    let Some(opponent) = actor_ref.opponent else {
        return Vec::new();
    };
    let mut players = vec![actor];
    if sim.combat.actor(opponent).is_some() {
        players.push(opponent);
    }
    let mut events = Vec::new();
    for player in &players {
        let active = sim
            .combat
            .actor(*player)
            .is_some_and(|actor| actor.duel_start.is_some());
        if active {
            events.extend(cancel(sim, *player));
            if let Some(actor_ref) = sim.combat.actor_mut(*player) {
                actor_ref.engaged_until = 0;
                actor_ref.foes.clear();
            }
            let catalog = sim.catalogs.combat.clone();
            let mut cleared = effects::clear_effects(&mut sim.combat, &catalog, *player);
            let restored = sim.combat.actor(*player).and_then(|actor| actor.duel_hp);
            if restored.is_some() {
                // An effect that heals as it ends must not add to the old health.
                cleared.retain(|event| {
                    !matches!(event, Event::Combat(CombatEvent::HealRequested { .. }))
                });
            }
            events.extend(cleared);
            if outcome == DuelOutcome::Defeat {
                // Java calls world.stop directly inside the active duel branch.
                sim.world.stop(*player, sim.tick as i64);
                if let Some(actor_ref) = sim.combat.actor_mut(*player) {
                    actor_ref.dead = false;
                }
            }
            if let Some(hp) = restored
                && let Some(actor_ref) = sim.combat.actor_mut(*player)
                && !actor_ref.dead
            {
                actor_ref.hp = hp.clamp(1, actor_ref.max_hp().max(1));
            }
        }
        if let Some(actor_ref) = sim.combat.actor_mut(*player) {
            actor_ref.invited = false;
            actor_ref.opponent = None;
            actor_ref.duel_start = None;
            actor_ref.duel_ready = 0;
            actor_ref.duel_leave = 0;
            actor_ref.duel_hp = None;
        }
    }
    let opponent_present = sim.combat.actor(opponent).is_some();
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.message = match outcome {
            DuelOutcome::Defeat => "Duel lost",
            DuelOutcome::Forfeit => "Duel lost: you left the duel area",
            DuelOutcome::InvitationExpired if opponent_present => "Duel invitation expired",
            _ => "Duel ended",
        }
        .to_string();
    }
    if let Some(actor_ref) = sim.combat.actor_mut(opponent) {
        actor_ref.message = match outcome {
            DuelOutcome::Defeat => "Duel won",
            DuelOutcome::Forfeit => "Duel won: your opponent left the duel area",
            DuelOutcome::Declined => "Duel invitation declined",
            DuelOutcome::Unavailable => "Duel unavailable",
            DuelOutcome::InvitationExpired => "Duel invitation expired",
            DuelOutcome::Ended => "Duel ended",
        }
        .to_string();
    }
    events
}

/// Java `MovementDispatcher.leaveBattle`: end the duel, cancel the cast, and
/// clear non-carrier effects. The caller owns removing the actor from its
/// battle roster.
pub fn leave_battle(sim: &mut Sim, actor: i64) -> Vec<Event> {
    if sim.combat.actor(actor).is_none() {
        return Vec::new();
    }
    // Travelling away or logging out forfeits a running duel.
    let outcome = if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| actor.duel_start.is_some())
    {
        DuelOutcome::Forfeit
    } else {
        DuelOutcome::Ended
    };
    let mut events = end_duel(sim, actor, outcome);
    events.extend(cancel(sim, actor));
    let catalog = sim.catalogs.combat.clone();
    events.extend(effects::clear_effects(&mut sim.combat, &catalog, actor));
    events
}
