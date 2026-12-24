//! DragonRaid turns, casts, ward accounting, and lair state.
//!
//! Java keeps raid casts beside the normal action lifecycle. This handler
//! follows the same split: raid actors never enter `ActionState`, and the
//! cast map is the only source of their windup frame.

use std::collections::BTreeSet;

use anyhow::Result;

use crate::events::event::Event;
use crate::events::presentation;
use crate::game::combat::core::effects;
use crate::game::combat::monsters;
use crate::game::combat::raid::{self, DragonRaid};
use crate::game::combat::state::action::DamageSpec;
use crate::game::combat::state::effect::EffectApply;
use crate::sim::state::Sim;

const LAIR: &str = "dragon_lair";

fn next_step(tick: u64) -> u64 {
    tick.div_ceil(5) * 5
}

fn next_wake(tick: u64) -> u64 {
    (tick / 5 + 1) * 5
}

pub(super) fn tick(sim: &mut Sim) -> Result<Vec<Event>> {
    let mut events = update_lair(sim);
    if sim.tick.is_multiple_of(5) {
        refresh(sim);
    }
    events.shrink_to_fit();
    Ok(events)
}

fn update_lair(sim: &mut Sim) -> Vec<Event> {
    let mut events = Vec::new();
    let mut any_in_region = false;
    let mut any_in_chamber = false;
    for session in sim.sessions.values() {
        if session.transferring
            || session.region != LAIR
            || (session.expires != 0 && sim.tick >= session.expires)
        {
            continue;
        }
        let Some(hero) = sim.combat.actor(session.character_id) else {
            continue;
        };
        if hero.dead || hero.hp <= 0 || hero.count("stealth") > 0 {
            continue;
        }
        any_in_region = true;
        if let Some(snapshot) = sim.world.snapshot(session.character_id)
            && raid::in_lair_chamber(snapshot.position)
        {
            any_in_chamber = true;
        }
    }

    let active: Vec<i64> = sim
        .monsters
        .spawned(LAIR)
        .into_iter()
        .map(|(id, _)| id)
        .collect();
    let awake = sim.monsters.awakened(LAIR);
    if !any_in_region && awake {
        sim.monsters.set_awakened(LAIR, false);
        for id in &active {
            let Some(actor) = sim.combat.actor_mut(*id) else {
                continue;
            };
            super::monster_turn::set_timer(actor, "hold", 0);
            if actor.target.take().is_some() {
                actor.target_generation += 1;
            }
            actor.set_retaliating(false);
            actor.set_returning(true);
            if let Some(movement) = actor.movement.as_mut() {
                movement.stop_moving(sim.tick as i64);
            }
            events.push(super::monster_decide_due::wake(sim, *id, 0));
        }
    }

    let retaliating = active.iter().any(|id| {
        sim.combat
            .actor(*id)
            .is_some_and(|actor| actor.retaliating() && !actor.dead && actor.hp > 0)
    });
    if !sim.monsters.awakened(LAIR) && (any_in_chamber || retaliating) {
        sim.monsters.set_awakened(LAIR, true);
        for id in &active {
            let Some(actor) = sim.combat.actor_mut(*id) else {
                continue;
            };
            actor.set_returning(false);
            events.push(super::monster_decide_due::wake(sim, *id, 0));
        }
    }
    events
}

fn refresh(sim: &mut Sim) {
    let mut live = BTreeSet::new();
    let mut boss_alive = false;
    for actor in sim.combat.actors.values() {
        if actor.region.as_deref() != Some(LAIR) {
            continue;
        }
        let Some(species) = actor.species() else {
            continue;
        };
        if !DragonRaid::handles(species) || actor.dead || actor.hp <= 0 {
            continue;
        }
        live.insert(actor.id);
        if species == raid::BOSS {
            boss_alive = true;
        }
    }
    let awake = sim.monsters.awakened(LAIR);
    sim.combat.raid.refresh(&live, awake, boss_alive);
}

pub(super) fn record_attacker(sim: &mut Sim, source: i64, target: i64) -> Result<Vec<Event>> {
    let source_hp = sim
        .combat
        .actor(source)
        .filter(|actor| actor.is_hero())
        .map_or(0, |actor| actor.hp);
    let species = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.species().map(str::to_string));
    if let Some(species) = species {
        sim.combat
            .raid
            .record_attacker(source, source_hp, &species, sim.tick);
    }
    Ok(Vec::new())
}

pub(super) fn windup_cleared(
    sim: &mut Sim,
    source: i64,
    target: i64,
    key: String,
    winding: bool,
) -> Result<Vec<Event>> {
    let Some(species) = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.species().map(str::to_string))
    else {
        return Ok(Vec::new());
    };
    if species == raid::BOSS {
        return Ok(Vec::new());
    }
    if winding && let Some(actor) = sim.combat.actor_mut(target) {
        // Java sets `m.impact = 0`: the pending hit is dropped without a
        // hero-style interrupt, message, or cooldown penalty.
        actor.action = None;
        actor.suspended_action = None;
    }
    if DragonRaid::handles(&species) {
        sim.combat.raid.clear_impact(target);
    }
    if winding {
        presentation::push(sim, Some(source), "broken", source, target, &key, 0);
    }
    Ok(Vec::new())
}

pub(super) fn turn(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    if !sim.tick.is_multiple_of(5) {
        let at = next_step(sim.tick);
        let target = sim.combat.actor(actor).and_then(|actor| actor.target);
        return Ok(vec![crate::events::schedule_monster_think(
            sim, actor, at, target,
        )]);
    }
    let Some(actor_ref) = sim.combat.actor(actor) else {
        return Ok(Vec::new());
    };
    if actor_ref.dead || actor_ref.hp <= 0 {
        return Ok(Vec::new());
    }
    if sim.combat.raid.turns.get(&actor) == Some(&sim.tick) {
        return Ok(Vec::new());
    }
    sim.combat.raid.turns.insert(actor, sim.tick);

    let mut events = turn_inner(sim, actor)?;
    if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| !actor.dead && actor.hp > 0)
    {
        let at = next_wake(sim.tick);
        let target = sim.combat.actor(actor).and_then(|actor| actor.target);
        events.push(crate::events::schedule_monster_think(
            sim, actor, at, target,
        ));
    }
    Ok(events)
}

fn turn_inner(sim: &mut Sim, actor: i64) -> Result<Vec<Event>> {
    let catalog = sim.catalogs.combat.clone();
    let Some(monster) = sim.combat.actor(actor).cloned() else {
        return Ok(Vec::new());
    };
    let Some(species) = monster.species().map(str::to_string) else {
        return Ok(Vec::new());
    };
    let Some(definition) = catalog.monster(&species).cloned() else {
        return Ok(Vec::new());
    };
    let adult = species == raid::BOSS;
    let lair = monster.region.as_deref() == Some(LAIR);
    let awake = sim.monsters.awakened(LAIR);

    if lair && !awake && monster.target.is_none() {
        let events = effects::clear_effects(&mut sim.combat, &catalog, actor);
        if let Some(actor_ref) = sim.combat.actor_mut(actor) {
            actor_ref.hp = actor_ref.original_max_hp;
            actor_ref.next_attack = 0;
            actor_ref.action = None;
            actor_ref.suspended_action = None;
            actor_ref.set_recovering(false);
            super::monster_turn::set_timer(actor_ref, "hold", 0);
            if let Some(movement) = actor_ref.movement.as_mut() {
                movement.set_speed_percent(100);
            }
        }
        sim.combat.raid.casts.remove(&actor);
        sim.combat.raid.casts_counted.remove(&actor);
        return Ok(events);
    }

    if lair
        && !adult
        && !sim
            .combat
            .actors
            .values()
            .any(|other| other.hp > 0 && other.species() == Some(raid::BOSS))
    {
        return Ok(Vec::new());
    }

    let stunned = sim.combat.actor(actor).is_some_and(|actor| actor.stunned());
    let mut cast_events = Vec::new();
    if let Some(cast) = sim.combat.raid.casts.get(&actor).cloned() {
        let resolved_already = sim.combat.raid.resolved.contains(&actor);
        if !adult && !resolved_already && (stunned || cast.impact == 0) {
            if let Some(current) = sim.combat.raid.casts.get_mut(&actor) {
                current.impact = 0;
            }
            sim.combat.raid.casts.remove(&actor);
        } else if sim.tick >= cast.end && sim.combat.raid.resolved.insert(actor) {
            cast_events = resolve_cast(sim, actor, &cast, adult)?;
            if let Some(current) = sim.combat.raid.casts.get_mut(&actor) {
                current.impact = 0;
            }
        }
        let next_attack = sim
            .combat
            .actor(actor)
            .map_or(0, |actor_ref| actor_ref.next_attack);
        if next_attack > 0 && sim.tick >= next_attack.saturating_sub(30) {
            sim.combat.raid.casts.remove(&actor);
        }
    }

    let monster = sim.combat.actor(actor).cloned().unwrap_or(monster);
    let victim = monster
        .target
        .and_then(|id| sim.combat.actor(id))
        .filter(|target| {
            target.is_hero() && target.hp > 0 && !target.dead && target.region == monster.region
        })
        .map(|target| target.id);
    if let Some(victim_id) = victim
        && sim.tick >= monster.next_attack
        && !sim.combat.raid.casts.contains_key(&actor)
    {
        let call = lair && adult && sim.now_ms >= sim.combat.raid.ready_ms;
        let in_range = sim
            .combat
            .actor(actor)
            .zip(sim.combat.actor(victim_id))
            .is_some_and(|(monster_ref, victim_ref)| {
                monster_ref.count("stealth") == 0
                    && monsters::within_reach(&sim.world, monster_ref, victim_ref, definition.reach)
            });
        if call
            || (!stunned
                && (adult
                    || sim
                        .combat
                        .actor(actor)
                        .is_some_and(|actor| actor.count("silenced") == 0))
                && in_range)
        {
            let skill = if call {
                "call_brood".to_string()
            } else if adult {
                let count = sim.combat.raid.casts_counted.entry(actor).or_insert(0);
                let index = *count;
                *count += 1;
                match index % 4 {
                    0 => "nullfire",
                    1 => "wingstorm",
                    2 => "rend",
                    _ => "cataclysm",
                }
                .to_string()
            } else {
                let count = sim.combat.raid.casts_counted.entry(actor).or_insert(0);
                *count += 1;
                if *count % 3 == 0 { "nova" } else { "breath" }.to_string()
            };
            let (delay, duration, reach) = cast_timing(&skill, f64::from(definition.nova_radius));
            let origin = sim.combat.actor(actor).and_then(|actor| actor.point);
            let hero_point = sim
                .combat
                .actor(victim_id)
                .and_then(|victim| monsters::live_position(&sim.world, victim));
            if let (Some(origin), Some(hero_point)) = (origin, hero_point) {
                let yaw =
                    f64::from(hero_point.x - origin.x).atan2(f64::from(hero_point.y - origin.y));
                let impact_tick = sim.tick + delay;
                sim.combat.raid.resolved.remove(&actor);
                sim.combat.raid.casts.insert(
                    actor,
                    raid::RaidCast {
                        key: skill.clone(),
                        victim: victim_id,
                        start: sim.tick,
                        end: impact_tick,
                        reach,
                        yaw,
                        impact: impact_tick,
                    },
                );
                if let Some(actor_ref) = sim.combat.actor_mut(actor) {
                    actor_ref.next_attack = sim.tick + duration + 30;
                }
                presentation::push(
                    sim,
                    Some(actor),
                    "swing",
                    actor,
                    victim_id,
                    &skill,
                    delay as i64,
                );
            }
        }
    }

    let mut recovery_events = Vec::new();
    if sim
        .combat
        .actor(actor)
        .is_some_and(|actor| actor.target.is_none() && actor.recovering())
    {
        recovery_events = super::monster_turn::regenerate(sim, actor, sim.tick);
    }

    let hold = sim.combat.raid.casts.contains_key(&actor)
        || stunned
        || sim
            .combat
            .actor(actor)
            .is_some_and(|actor| actor.count("nature_root") > 0);
    let slow = sim.combat.actor(actor).map_or(0, |actor| {
        50 * actor.count("wall_slow")
            + 20 * actor.count("impale_slow")
            + 10 * actor.count("chilled")
            + 18 * actor.count("trident_slow")
            + 6 * actor.count("spear_slow")
    });
    let speed = 100 + definition.move_bonus - slow;
    if let Some(actor_ref) = sim.combat.actor_mut(actor) {
        super::monster_turn::set_timer(actor_ref, "hold", if hold { sim.tick + 6 } else { 0 });
        if let Some(movement) = actor_ref.movement.as_mut() {
            movement.set_speed_percent(speed);
        }
    }
    let mut events = cast_events;
    events.extend(recovery_events);
    Ok(events)
}

fn cast_timing(skill: &str, nova_radius: f64) -> (u64, u64, f64) {
    let delay = match skill {
        "wingstorm" => 460,
        "rend" => 70,
        "breath" | "nullfire" => 130,
        _ => 175,
    };
    let duration = match skill {
        "wingstorm" => 520,
        "rend" => 135,
        "breath" | "nullfire" => 240,
        _ => 285,
    };
    let reach = match skill {
        "call_brood" => 0.0,
        "wingstorm" => 13.0,
        "nullfire" => 13.0,
        "breath" => 5.0,
        "rend" => 10.0,
        _ => nova_radius,
    };
    (delay, duration, reach)
}

fn resolve_cast(
    sim: &mut Sim,
    actor: i64,
    cast: &raid::RaidCast,
    adult: bool,
) -> Result<Vec<Event>> {
    presentation::push(
        sim,
        Some(actor),
        "monster_impact",
        actor,
        cast.victim,
        &cast.key,
        cast.end as i64,
    );
    if cast.key == "call_brood" {
        return Ok(summon_brood(sim));
    }
    let Some(monster) = sim.combat.actor(actor).cloned() else {
        return Ok(Vec::new());
    };
    let Some(species) = monster.species().map(str::to_string) else {
        return Ok(Vec::new());
    };
    let Some(definition) = sim.catalogs.combat.monster(&species).cloned() else {
        return Ok(Vec::new());
    };
    let slam = cast.key == "wingstorm";
    let radial = slam || cast.key == "cataclysm" || cast.key == "nova";
    let power = if radial {
        definition.nova_power
    } else {
        raid::power(&species, &definition, &sim.catalogs.monsters)
    };
    let hero_ids: Vec<i64> = sim
        .combat
        .actors
        .values()
        .filter(|actor| {
            actor.is_hero() && actor.hp > 0 && !actor.dead && actor.region == monster.region
        })
        .map(|actor| actor.id)
        .collect();
    let mut events = Vec::new();
    for hero_id in hero_ids {
        let Some(hero) = sim.combat.actor(hero_id).cloned() else {
            continue;
        };
        if !sim.combat.actor(actor).is_some_and(|monster| {
            monsters::within_reach(&sim.world, monster, &hero, cast.reach - monster.radius)
        }) {
            continue;
        }
        let Some(hero_point) = monsters::live_position(&sim.world, &hero) else {
            continue;
        };
        let Some(origin) = monster.point else {
            continue;
        };
        let dx = f64::from(hero_point.x - origin.x);
        let dz = f64::from(hero_point.y - origin.y);
        let forward = dx * cast.yaw.sin() + dz * cast.yaw.cos();
        if !radial && forward < dx.hypot(dz) * if cast.key == "rend" { 0.15 } else { 0.86 } {
            continue;
        }
        let hp_before = hero.hp;
        let damage_events =
            super::damage_requested::handle(sim, actor, hero_id, DamageSpec::fixed(power))?;
        let hp_after = sim.combat.actor(hero_id).map_or(0, |actor| actor.hp);
        let loss = hp_before.saturating_sub(hp_after);
        let mut status_events = Vec::new();
        if loss > 0 && loss < hp_before && hp_after > 0 {
            let status =
                if slam || cast.key == "cataclysm" || (species.ends_with("_thunder") && radial) {
                    Some(("bonk_stun", 1, 1, if adult { 150 } else { 65 }))
                } else if species.ends_with("_fire") {
                    Some(("burn", 3, 7, 500))
                } else if species.ends_with("_frost") {
                    Some(("chilled", 2, 4, 350))
                } else {
                    None
                };
            if let Some((effect_id, stacks, cap, duration)) = status
                && let Some(effect) = sim.catalogs.combat.effect(effect_id).cloned()
            {
                let mut apply =
                    EffectApply::from_definition(&effect, actor, hero_id, 6, stacks)
                        .with_duration_ticks(duration);
                apply.max_stacks = cap;
                status_events = super::effect_apply_requested::handle(sim, apply)?;
            }
        }
        events.extend(status_events);
        events.extend(damage_events);
    }
    Ok(events)
}

fn summon_brood(sim: &mut Sim) -> Vec<Event> {
    let now = sim.now_ms;
    if now < sim.combat.raid.ready_ms {
        return Vec::new();
    }
    let deadline = now.saturating_add(raid::COOLDOWN_MS);
    match sim.store.claim_brood(now, deadline) {
        Ok(true) => {
            sim.combat.raid.ready_ms = deadline;
            super::monster_summon_brood::handle(sim).unwrap_or_else(|error| {
                eprintln!("Brood summon deferred: {error}");
                Vec::new()
            })
        }
        Ok(false) => {
            match sim.store.brood_ready() {
                Ok(ready) => sim.combat.raid.ready_ms = ready,
                Err(error) => {
                    eprintln!("Brood summon deferred: {error}");
                    sim.combat.raid.ready_ms = now.saturating_add(5000);
                }
            }
            Vec::new()
        }
        Err(error) => {
            eprintln!("Brood summon deferred: {error}");
            sim.combat.raid.ready_ms = now.saturating_add(5000);
            Vec::new()
        }
    }
}
