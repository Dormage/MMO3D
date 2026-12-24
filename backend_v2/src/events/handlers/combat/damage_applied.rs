use anyhow::Result;

use crate::events::{Event, presentation};
use crate::game::combat::state::actor::Combatant;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    source: i64,
    target: i64,
    amount: i32,
    _absorbed: i32,
    _hp_before: i32,
    _hp_after: i32,
    dot_source: bool,
) -> Result<Vec<Event>> {
    let now = sim.tick;
    let source_hero = sim
        .combat
        .actor(source)
        .is_some_and(|actor| actor.is_hero());
    let target_hero = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_hero());
    let target_monster = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster());

    if source_hero && target_monster {
        presentation::push(
            sim,
            Some(source),
            "hit",
            source,
            target,
            "",
            i64::from(amount),
        );
    } else if source_hero && target_hero {
        presentation::push(
            sim,
            Some(source),
            "duel_hit",
            source,
            target,
            "",
            i64::from(amount),
        );
    } else if !source_hero && target_hero {
        presentation::push(
            sim,
            Some(source),
            "hurt",
            source,
            target,
            "",
            i64::from(amount),
        );
    }

    let target_foe = signed_foe(sim, target);
    let source_foe = signed_foe(sim, source);
    if !dot_source {
        if source_hero {
            if let Some(actor) = sim.combat.actor_mut(source) {
                engage(actor, target_foe, true, now);
            }
            if target_hero && let Some(actor) = sim.combat.actor_mut(target) {
                engage(actor, source_foe, false, now);
            }
        } else if target_hero && let Some(actor) = sim.combat.actor_mut(target) {
            engage(actor, source_foe, false, now);
        }
    }
    if target_hero && let Some(actor) = sim.combat.actor_mut(target) {
        actor.next_regen = now.saturating_add(500);
    }
    Ok(Vec::new())
}

fn engage(actor: &mut Combatant, foe: i64, attack: bool, now: u64) {
    let aggressive = attack || (actor.aggressive && actor.engaged_until > now);
    actor.aggressive = aggressive;
    let until = now.saturating_add(if aggressive { 1500 } else { 1000 });
    actor.engaged_until = until;
    actor.foes.insert(foe, until);
}

fn signed_foe(sim: &Sim, id: i64) -> i64 {
    if sim.combat.actor(id).is_some_and(|actor| actor.is_hero()) {
        -id
    } else {
        id
    }
}
