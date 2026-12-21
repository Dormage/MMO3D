//! Frame data for the combat protocol.
//!
//! The client receives the same camelCase JSON shape as the Java server. This
//! module only reads combat state and copies it into the frozen wire model.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::Value;

use crate::game::models::combat::{CastView, EffectView, Frame, Status, Windup};
use crate::sim::state::Sim;

use super::state::monster::MonsterMemory;

pub fn build(sim: &mut Sim, region: &str, viewer: i64, events: Vec<Value>) -> Frame {
    let now = sim.tick as i64;
    let mut heroes: BTreeMap<i64, Status> = BTreeMap::new();
    let mut monsters: BTreeMap<i64, Status> = BTreeMap::new();
    for (id, actor) in sim.combat.actors.iter() {
        if actor.region.as_deref() != Some(region) {
            continue;
        }
        if actor.is_hero() {
            let hostile = if *id == viewer {
                false
            } else {
                sim.combat.hostile(viewer, *id)
            };
            heroes.insert(
                *id,
                Status {
                    hp: actor.hp,
                    max: actor.max_hp(),
                    target: wire_target(sim, actor.target),
                    name: Some(actor.name.clone()),
                    effects: effect_views(sim, actor),
                    cast: actor.action.as_ref().map(|action| CastView {
                        slot: action.slot as usize,
                        key: action.ability_key.clone(),
                        victim: wire_target(sim, action.target),
                        start: action.started_tick as i64,
                        end: action.end_tick as i64,
                    }),
                    windup: None,
                    hostile: Some(hostile),
                },
            );
        } else {
            let windup = actor
                .action
                .as_ref()
                .filter(|_| now < actor.action.as_ref().map_or(0, |a| a.commit_tick) as i64)
                .map(|action| {
                    let reach = actor
                        .species()
                        .and_then(|species| sim.catalogs.combat.monster(species))
                        .map(|definition| {
                            if actor.nova_active() {
                                f64::from(definition.nova_radius)
                            } else {
                                definition.reach
                            }
                        })
                        .unwrap_or(0.0)
                        + actor.radius;
                    Windup {
                        key: action.ability_key.clone(),
                        victim: wire_target(sim, action.target),
                        start: action.started_tick as i64,
                        end: action.commit_tick as i64,
                        reach,
                        yaw: None,
                    }
                });
            monsters.insert(
                *id,
                Status {
                    hp: actor.hp,
                    max: actor.max_hp(),
                    target: wire_target(sim, actor.target),
                    name: None,
                    effects: effect_views(sim, actor),
                    cast: None,
                    windup,
                    hostile: None,
                },
            );
        }
    }
    let Some(mut view) = sim.combat.actor(viewer).cloned() else {
        return Frame::empty();
    };
    if region == "arena" && !heroes.contains_key(&viewer) {
        heroes.insert(
            viewer,
            Status {
                hp: view.hp,
                max: view.max_hp(),
                target: 0,
                name: Some(view.name.clone()),
                effects: BTreeMap::new(),
                cast: None,
                windup: None,
                hostile: Some(false),
            },
        );
    }
    let now_u = sim.tick;
    view.foes.retain(|_, until| *until > now_u);
    let opponent_name = view
        .opponent
        .and_then(|id| sim.combat.actor(id.unsigned_abs() as i64))
        .map(|actor| actor.name.clone())
        .unwrap_or_default();
    let cooldowns = view
        .abilities
        .iter()
        .filter(|(slot, key)| **slot > 0 && !key.is_empty())
        .filter_map(|(_, key)| {
            let end = *view.cooldowns.get(key)?;
            (end as i64 > now).then_some((key.clone(), end as i64))
        })
        .collect();
    let engagement = if now >= view.engaged_until as i64 {
        0
    } else if view.aggressive {
        2
    } else {
        1
    };
    let message = std::mem::take(&mut view.message);
    if let Some(actor) = sim.combat.actor_mut(viewer) {
        actor.message = message.clone();
        actor.message.clear();
    }
    let pvp = region == "graveyard" || region == "arena";
    Frame {
        tick: now,
        resources: Vec::new(),
        heroes,
        monsters,
        events,
        cooldowns,
        gcd: view.gcd_until as i64,
        message,
        opponent: view.opponent.unwrap_or(0),
        invited: view.invited,
        duel: view.duel_start.is_some(),
        opponent_name,
        pvp,
        inspected: wire_target(sim, view.inspected),
        engagement,
        foes: view.foes.keys().copied().collect::<BTreeSet<i64>>(),
    }
}

fn wire_target(sim: &Sim, target: Option<i64>) -> i64 {
    let Some(target) = target else {
        return 0;
    };
    if sim.combat.actor(target).is_some_and(|actor| actor.is_hero()) {
        -target
    } else {
        target
    }
}

fn effect_views(sim: &Sim, actor: &super::state::actor::Combatant) -> BTreeMap<String, EffectView> {
    let mut result: BTreeMap<String, EffectView> = BTreeMap::new();
    for instance in actor.effects.entries() {
        if instance.carrier || (instance.hidden && !instance.has_tag("debuff")) {
            continue;
        }
        let view = result.entry(instance.effect_id.clone()).or_default();
        view.count = view.count.saturating_add(instance.stacks);
        view.tier = view.tier.max(instance.tier);
        view.source = instance.source;
        view.absorbed = view.absorbed.saturating_add(instance.absorbed);
        view.end = view.end.max(instance.expires_tick as i64);
        if instance.next_tick != 0
            && (view.next == 0 || (instance.next_tick as i64) < view.next)
        {
            view.next = instance.next_tick as i64;
        }
    }
    if let Some(MemoryWard { collector, owner, end_tick, seals }) =
        actor.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Ward {
                owner,
                end_tick,
                seals,
            } => Some(MemoryWard {
                collector: actor
                    .species()
                    .and_then(|species| sim.catalogs.combat.monster(species))
                    .is_some_and(|definition| definition.collector),
                owner: *owner,
                end_tick: *end_tick,
                seals: *seals,
            }),
            _ => None,
        })
    {
        if owner != 0 {
            let key = if collector {
                "blood_contract"
            } else {
                "sun_seal"
            };
            result.insert(
                key.to_string(),
                EffectView {
                    count: (3 - seals).max(0),
                    source: owner,
                    end: end_tick as i64,
                    ..Default::default()
                },
            );
        }
    }
    result
}

struct MemoryWard {
    collector: bool,
    owner: i64,
    end_tick: u64,
    seals: i32,
}
