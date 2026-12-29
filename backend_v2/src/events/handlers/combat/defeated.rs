use anyhow::Result;
use rand::Rng;

use crate::events::event::Phase;
use crate::events::{
    CombatEvent, DuelOutcome, Event, InventoryEvent, SurvivalEvent, SurvivalOutcome, presentation,
};
use crate::game::combat::core::effects;
use crate::game::combat::monsters;
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

use super::{cancel_requested, duel_end};

pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    killer: Option<i64>,
    from_effect: bool,
) -> Result<Vec<Event>> {
    let Some(dead) = sim.combat.actor(actor).cloned() else {
        return Ok(Vec::new());
    };
    if dead.dead || dead.frozen {
        return Ok(Vec::new());
    }
    if dead.is_hero() {
        let mut events = down(sim, actor, killer);
        // Arena fights and survival runs are safe.
        if dead.arena_match.is_none() {
            events.push(Event::Inventory(InventoryEvent::DeathPenalty {
                id: actor,
                killer,
            }));
        }
        if let Some(run) = dead.arena_match
            && sim.survival.runs.contains_key(&run)
        {
            events.push(Event::Survival(SurvivalEvent::Finish {
                run,
                outcome: SurvivalOutcome::Defeated,
            }));
        }
        return Ok(events);
    }
    if dead.is_monster() {
        return Ok(monster_death(sim, actor, killer, from_effect));
    }
    Ok(Vec::new())
}

/// Java `Battle.down`: leave combat state, clear effects, end any duel, and
/// cancel the heroes who were fighting the fallen hero. The reviving hero
/// keeps its identity and returns on the normal five tick turn cadence.
fn down(sim: &mut Sim, actor: i64, killer: Option<i64>) -> Vec<Event> {
    let now = sim.tick;
    let mut events = Vec::new();
    let ranked = sim
        .combat
        .actor(actor)
        .and_then(|fallen| fallen.arena_match)
        .is_some_and(|id| sim.arena.matches.contains_key(&id));

    // `duelHit` disengages the surviving hero before it calls down for a
    // non-active duel. Active duels end through DuelEndRequested instead.
    if let Some(killer) = killer
        && sim
            .combat
            .actor(killer)
            .is_some_and(|hero| hero.is_hero() && hero.target == Some(actor))
        && let Some(hero) = sim.combat.actor_mut(killer)
    {
        hero.engaged_until = 0;
        hero.foes.clear();
    }

    if let Some(fallen) = sim.combat.actor_mut(actor) {
        fallen.dead = true;
        fallen.hp = 0;
        fallen.engaged_until = 0;
        fallen.foes.clear();
    }
    // Java down calls cancel before clearing effects, then endDuel, then sets
    // the revive timer, stops movement, and cancels other heroes.
    events.extend(cancel_requested::cancel(sim, actor));
    let catalog = sim.catalogs.combat.clone();
    events.extend(effects::clear_effects(&mut sim.combat, &catalog, actor));
    events.extend(duel_end::end(sim, actor, DuelOutcome::Ended));
    if let Some(fallen) = sim.combat.actor_mut(actor) {
        fallen.revive_at = if ranked {
            // Whoever falls in a ranked match stays down until it ends.
            u64::MAX
        } else {
            now.saturating_add(300)
        };
    }
    sim.world.stop(actor, now as i64);

    let others: Vec<i64> = sim
        .combat
        .actors
        .iter()
        .filter_map(|(id, other)| (other.is_hero() && *id != actor).then_some(*id))
        .collect();
    for id in others {
        if sim
            .combat
            .actor(id)
            .is_some_and(|other| other.target == Some(actor))
        {
            let owner = sim.world.snapshot(id).map(|snapshot| snapshot.owner);
            events.extend(cancel_requested::cancel(sim, id));
            if owner == Some(MovementOwner::CombatChase) {
                sim.world.stop(id, now as i64);
            }
        }
        if let Some(other) = sim.combat.actor_mut(id)
            && other.inspected == Some(actor)
        {
            other.inspected = None;
        }
    }

    let from = killer
        .filter(|id| {
            sim.combat
                .actor(*id)
                .is_some_and(|attacker| attacker.is_monster())
        })
        .unwrap_or(0);
    presentation::push(sim, killer, "down", from, actor, "", 0);
    events
}

/// Java monster death: report the event first, cancel heroes targeting the
/// corpse, and let the population schedule respawn. The dying mob stays in the
/// world until the cleanup event removes it.
fn monster_death(sim: &mut Sim, actor: i64, killer: Option<i64>, from_effect: bool) -> Vec<Event> {
    let now = sim.tick;
    let species = sim
        .combat
        .actor(actor)
        .and_then(|monster| monster.species())
        .unwrap_or_default()
        .to_string();
    let mut events = Vec::new();
    let dead = sim.combat.actor(actor).cloned();
    let arena_run = dead.as_ref().and_then(|monster| monster.arena_match);
    let mob_region = dead
        .as_ref()
        .and_then(|monster| monster.region.clone())
        .unwrap_or_default();
    let point = dead
        .as_ref()
        .and_then(|monster| monster.point)
        .unwrap_or(Point::new(0, 0, 0));
    let anchor = dead
        .as_ref()
        .and_then(|monster| monsters::anchor(&sim.world, monster, &mob_region))
        .unwrap_or(point);

    if let Some(monster) = sim.combat.actor_mut(actor) {
        monster.dead = true;
        monster.hp = 0;
        monster.action = None;
        monster.suspended_action = None;
    }
    // A raid effect tick runs inside `DragonRaid.turn`, which drops the cast
    // immediately when the boss or brood dies. A hit from a hero leaves the
    // cast in place until the next raid refresh, so only effect ticks clear it.
    if from_effect && crate::game::combat::raid::DragonRaid::handles(&species) {
        sim.combat.raid.casts.remove(&actor);
    }

    if let Some(run) = arena_run {
        // Arena monsters are not owned by the population. Report the kill for
        // the run and remove the corpse; the run immediately replaces the slot.
        let mut events = announce_death(sim, actor, killer, &species, now);
        events.push(Event::Survival(SurvivalEvent::Kill { run, actor, killer }));
        events.push(Event::Scheduled {
            at: now.saturating_add(1),
            phase: Phase::Cleanup,
            event: Box::new(Event::Combat(CombatEvent::MonsterRemove { actor })),
        });
        return events;
    }

    // Java `strike` accepts the death only when the population still owns the
    // monster. Without that slot there is no death event, no cancellation, and
    // no loot.
    let Some((region, due)) = sim.monsters.died(actor, now) else {
        return vec![Event::Scheduled {
            at: now.saturating_add(1),
            phase: Phase::Cleanup,
            event: Box::new(Event::Combat(CombatEvent::MonsterRemove { actor })),
        }];
    };
    let mut dismissed = Vec::new();
    if species == "black_dragon" {
        dismissed = sim.monsters.dismiss_brood();
    }
    events.extend(announce_death(sim, actor, killer, &species, now));

    if let Some(dead) = &dead {
        events.extend(relic_drops(sim, dead, point, anchor, || {
            rand::rng().random_ratio(1, 200)
        }));
    }

    events.push(Event::Scheduled {
        at: due,
        phase: Phase::Simulation,
        event: Box::new(Event::Combat(CombatEvent::MonsterPopulationDue { region })),
    });
    if let Some(hero) =
        killer.filter(|id| sim.combat.actor(*id).is_some_and(|actor| actor.is_hero()))
    {
        events.push(Event::Inventory(InventoryEvent::MonsterLoot {
            id: hero,
            species,
            point,
            anchor,
        }));
    }
    for id in dismissed {
        events.push(Event::Scheduled {
            at: now.saturating_add(1),
            phase: Phase::Cleanup,
            event: Box::new(Event::Combat(CombatEvent::MonsterRemove { actor: id })),
        });
    }
    events.push(Event::Scheduled {
        at: now.saturating_add(1),
        phase: Phase::Cleanup,
        event: Box::new(Event::Combat(CombatEvent::MonsterRemove { actor })),
    });
    events
}

/// One independent roll per recent contributor, after the population has
/// confirmed a world death. Keep this independent of the last-hit reward.
pub(super) fn relic_drops(
    sim: &Sim,
    boss: &crate::game::combat::state::actor::Combatant,
    point: Point,
    anchor: Point,
    mut won: impl FnMut() -> bool,
) -> Vec<Event> {
    let Some(species) = boss.species() else {
        return Vec::new();
    };
    let mut drops = Vec::new();
    for (&id, &last_hit) in &boss.relic_hits {
        if sim.tick.saturating_sub(last_hit) <= 6_000
            && sim.combat.actor(id).is_some_and(|hero| {
                hero.is_hero()
                    && hero.alive()
                    && hero.region == boss.region
                    && hero.arena_match.is_none()
            })
            && won()
        {
            drops.push(Event::Inventory(InventoryEvent::BossRelic {
                id,
                species: species.to_owned(),
                point,
                anchor,
            }));
        }
    }
    drops
}

fn announce_death(
    sim: &mut Sim,
    actor: i64,
    killer: Option<i64>,
    species: &str,
    now: u64,
) -> Vec<Event> {
    let mut events = Vec::new();
    let from = killer
        .filter(|id| sim.combat.actor(*id).is_some_and(|actor| actor.is_hero()))
        .unwrap_or(0);
    presentation::push(sim, killer, "death", from, actor, species, 0);

    let heroes: Vec<i64> = sim
        .combat
        .actors
        .iter()
        .filter_map(|(id, other)| (other.is_hero() && *id != actor).then_some(*id))
        .collect();
    for id in heroes {
        if sim
            .combat
            .actor(id)
            .is_some_and(|hero| hero.target == Some(actor))
        {
            let owner = sim.world.snapshot(id).map(|snapshot| snapshot.owner);
            events.extend(cancel_requested::cancel(sim, id));
            if owner == Some(MovementOwner::CombatChase) {
                sim.world.stop(id, now as i64);
            }
            if killer == Some(id)
                && let Some(hero) = sim.combat.actor_mut(id)
            {
                hero.engaged_until = 0;
                hero.foes.clear();
            }
        }
    }
    events
}
