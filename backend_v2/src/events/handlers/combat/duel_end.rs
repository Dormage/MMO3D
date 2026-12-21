use anyhow::Result;

use crate::events::{DuelOutcome, Event};
use crate::game::combat::core::effects;
use crate::sim::state::Sim;

use super::cancel_requested;

pub(super) fn handle(sim: &mut Sim, actor: i64, outcome: DuelOutcome) -> Result<Vec<Event>> {
    Ok(end(sim, actor, outcome))
}

/// Java `Battle.endDuel`: end the duel for both sides, clear their combat
/// effects, and restore the duel fields. A defeat also heals both sides and
/// resets their cooldowns, matching the legacy duel victory rule.
pub(super) fn end(sim: &mut Sim, actor: i64, outcome: DuelOutcome) -> Vec<Event> {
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
            events.extend(cancel_requested::cancel(sim, *player));
            if let Some(actor_ref) = sim.combat.actor_mut(*player) {
                actor_ref.engaged_until = 0;
                actor_ref.aggressive = false;
                actor_ref.foes.clear();
            }
            let catalog = sim.catalogs.combat.clone();
            effects::clear_effects(&mut sim.combat, &catalog, *player);
            if outcome == DuelOutcome::Defeat {
                // Java calls world.stop directly inside the active duel branch.
                sim.world.stop(*player, sim.tick as i64);
                if let Some(actor_ref) = sim.combat.actor_mut(*player) {
                    actor_ref.dead = false;
                    actor_ref.hp = actor_ref.max_hp();
                    actor_ref.cooldowns.clear();
                    actor_ref.item_cooldowns.clear();
                    actor_ref.gcd_until = 0;
                    actor_ref.next_attack = 0;
                }
            }
        }
        if let Some(actor_ref) = sim.combat.actor_mut(*player) {
            actor_ref.invited = false;
            actor_ref.opponent = None;
            actor_ref.duel_start = None;
        }
    }
    let opponent_present = sim.combat.actor(opponent).is_some();
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        actor_ref.message = match outcome {
            DuelOutcome::Defeat => "Duel lost",
            DuelOutcome::InvitationExpired if opponent_present => "Duel invitation expired",
            _ => "Duel ended",
        }
        .to_string();
    }
    if let Some(actor_ref) = sim.combat.actor_mut(opponent) {
        actor_ref.message = match outcome {
            DuelOutcome::Defeat => "Duel won",
            DuelOutcome::Declined => "Duel invitation declined",
            DuelOutcome::Unavailable => "Duel unavailable",
            DuelOutcome::InvitationExpired => "Duel invitation expired",
            DuelOutcome::Ended => "Duel ended",
        }
        .to_string();
    }
    events
}
