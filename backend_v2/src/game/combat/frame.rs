//! Frame data for the combat protocol.
//!
//! The client receives the same camelCase JSON shape as the Java server. This
//! module only reads combat state and copies it into the frozen wire model.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use crate::content::combat::StackScope;
use crate::game::combat::core::actions;
use crate::game::combat::core::cleanup::DUEL_RADIUS;
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::EffectInstance;
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::combat::state::world::same_party;
use crate::game::models::combat::{
    CastView, CombatEvent, DuelArea, EffectView, Frame, Status, Windup,
};
use crate::game::services::gathering::GatheringState;
use crate::protocol::ProtocolError;
use crate::protocol::messages::roster::{Roster, SharedRoster, StatusBlock};
use crate::sim::state::Sim;

/// Not a character id: the viewer of statuses that everyone sees alike.
const NOBODY: i64 = 0;

pub fn build(sim: &mut Sim, region: &str, viewer: i64, events: Arc<Vec<CombatEvent>>) -> Frame {
    let resources = Arc::new(sim.gathering.snapshot(region_key(region)));
    let combat_region = region_key(region);
    let actors: Vec<i64> = sim
        .combat
        .actors
        .iter()
        .filter(|(_, actor)| actor.region.as_deref() == Some(combat_region))
        .map(|(id, _)| *id)
        .collect();
    build_with(sim, region, viewer, events, resources, &actors)
}

pub fn build_with(
    sim: &mut Sim,
    region: &str,
    viewer: i64,
    events: Arc<Vec<CombatEvent>>,
    resources: Arc<Vec<GatheringState>>,
    actors: &[i64],
) -> Frame {
    let combat_region = region_key(region);
    let viewer_match = sim.combat.actor(viewer).and_then(|actor| actor.arena_match);
    let mut frame = Frame::empty();
    for id in actors {
        let Some(actor) = sim.combat.actor(*id) else {
            continue;
        };
        if (viewer_match.is_some() || combat_region == "arena") && actor.arena_match != viewer_match
        {
            continue;
        }
        add_status(sim, &mut frame, *id, viewer, combat_region);
    }
    finish(sim, region, viewer, events, resources, frame)
}

/// Encode the statuses that look the same to everyone on a world map.
pub fn roster(sim: &Sim, region: &str, actors: &[i64]) -> Result<Roster, ProtocolError> {
    let mut shared = Frame::empty();
    let mut personal = Vec::new();
    let mut open = Vec::new();
    for id in actors {
        let Some(actor) = sim.combat.actor(*id) else {
            continue;
        };
        if actor.is_hero() && actor.in_open_pvp() {
            open.push((*id, actor.party));
        }
        // Players only see their own disrupt marks on somebody else.
        if actor
            .effects
            .entries()
            .iter()
            .any(|effect| effect.effect_id == "disrupt")
        {
            personal.push(*id);
        } else {
            add_status(sim, &mut shared, *id, NOBODY, region);
        }
    }
    open.sort_unstable();
    Ok(Roster {
        heroes: StatusBlock::encode(&shared.heroes)?,
        monsters: StatusBlock::encode(&shared.monsters)?,
        personal,
        open,
    })
}

/// The same frame as `build_with`, from the roster of a world map.
pub fn build_shared(
    sim: &mut Sim,
    region: &str,
    viewer: i64,
    events: Arc<Vec<CombatEvent>>,
    resources: Arc<Vec<GatheringState>>,
    roster: Arc<Roster>,
) -> Frame {
    let mut frame = Frame::empty();
    for id in &roster.personal {
        add_status(sim, &mut frame, *id, viewer, region);
    }
    let mut hostile = Vec::new();
    if let Some(view) = sim.combat.actor(viewer) {
        if view.in_open_pvp() {
            hostile.extend(
                roster
                    .open
                    .iter()
                    .filter(|(id, party)| *id != viewer && !same_party(view.party, *party))
                    .map(|(id, _)| *id),
            );
        }
        hostile.extend(view.opponent.filter(|id| sim.combat.hostile(viewer, *id)));
        hostile.sort_unstable();
        hostile.dedup();
    }
    frame.shared = Some(SharedRoster { roster, hostile });
    finish(sim, region, viewer, events, resources, frame)
}

/// Add one actor's status to the frame, as this viewer sees it.
fn add_status(sim: &Sim, frame: &mut Frame, id: i64, viewer: i64, combat_region: &str) {
    let now = sim.tick as i64;
    let Some(actor) = sim.combat.actor(id) else {
        return;
    };
    if actor.region.as_deref() != Some(combat_region) || actor.spectating {
        return;
    }
    if actor.is_hero() {
        frame.heroes.insert(
            id,
            Status {
                hp: actor.hp,
                max: actor.max_hp(),
                target: wire_target(sim, actor.target),
                name: Some(actor.name.clone()),
                effects: effect_views(sim, actor, viewer, combat_region),
                cast: actions::cast_action(actor).map(|action| CastView {
                    slot: action.slot as usize,
                    key: action.ability_key.clone(),
                    victim: wire_target(sim, action.target),
                    start: action.started_tick as i64,
                    end: action.end_tick as i64,
                }),
                windup: None,
                hostile: Some(sim.combat.hostile(viewer, id)),
            },
        );
    } else if include_monster(sim, actor, viewer, now) {
        let raid = actor
            .species()
            .is_some_and(crate::game::combat::raid::DragonRaid::handles);
        let windup = if raid {
            sim.combat.raid.casts.get(&id).map(|cast| Windup {
                key: cast.key.clone(),
                victim: cast.victim,
                start: cast.start as i64,
                end: cast.end as i64,
                reach: cast.reach,
                yaw: Some(cast.yaw),
            })
        } else {
            actions::cast_action(actor)
                .filter(|action| actor.hp > 0 && now < action.commit_tick as i64)
                .map(|action| {
                    let definition = actor
                        .species()
                        .and_then(|species| sim.catalogs.combat.monster(species));
                    let reach = definition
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
                        key: crate::game::combat::monsters::cast_key(
                            actor.species().unwrap_or_default(),
                            definition,
                            &action.ability_key,
                            action.slot,
                            actor.nova_active(),
                        ),
                        victim: action.target.unwrap_or(0),
                        start: action.started_tick as i64,
                        end: action.commit_tick as i64,
                        reach,
                        yaw: None,
                    }
                })
        };
        frame.monsters.insert(
            id,
            Status {
                hp: actor.hp,
                max: actor.max_hp(),
                target: actor.target.unwrap_or(0),
                name: None,
                effects: effect_views(sim, actor, viewer, combat_region),
                cast: None,
                windup,
                hostile: None,
            },
        );
    }
}

/// Fill in the part of the frame that belongs to the viewer alone.
fn finish(
    sim: &mut Sim,
    region: &str,
    viewer: i64,
    events: Arc<Vec<CombatEvent>>,
    resources: Arc<Vec<GatheringState>>,
    frame: Frame,
) -> Frame {
    let now = sim.tick as i64;
    let now_u = sim.tick;
    let combat_region = region_key(region);
    let message = sim
        .combat
        .actor_mut(viewer)
        .map(|actor| {
            actor.foes.retain(|_, until| *until > now_u);
            std::mem::take(&mut actor.message)
        })
        .unwrap_or_default();
    let Frame {
        mut heroes,
        monsters,
        shared,
        ..
    } = frame;
    let Some(view) = sim.combat.actor(viewer) else {
        return Frame::empty();
    };
    if combat_region == "arena" && !heroes.contains_key(&viewer) {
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
    let opponent_name = view
        .opponent
        .and_then(|id| sim.combat.actor(id))
        .filter(|actor| actor.is_hero() && actor.region.as_deref() == Some(combat_region))
        .map(|actor| actor.name.clone())
        .unwrap_or_default();
    let cooldowns = view
        .abilities
        .iter()
        .filter(|(slot, key)| **slot > 0 && !key.is_empty())
        .filter_map(|(slot, key)| {
            let uid = *view.item_uids.get(slot)?;
            let end = *view.item_cooldowns.get(&uid)?;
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
    let pvp = !view.safe;
    let duel_area = view.duel_start.map(|center| DuelArea {
        center: [center.x, center.height, center.y],
        radius: (DUEL_RADIUS * 1000.0) as i32,
        leave: view.duel_leave as i64,
        rival_leave: view
            .opponent
            .and_then(|id| sim.combat.actor(id))
            .map_or(0, |rival| rival.duel_leave as i64),
    });
    Frame {
        tick: now,
        resources,
        heroes,
        monsters,
        events,
        cooldowns,
        gcd: view.gcd_until as i64,
        message,
        opponent: view.opponent.unwrap_or(0),
        invited: view.invited,
        duel: view.duel_start.is_some(),
        duel_ready: view.duel_ready as i64,
        opponent_name,
        pvp,
        inspected: wire_target(sim, view.inspected),
        engagement,
        foes: view.foes.keys().copied().collect::<BTreeSet<i64>>(),
        duel_area,
        shared,
    }
}

pub(crate) fn region_key(region: &str) -> &str {
    if region.starts_with("arena-") {
        "arena"
    } else {
        region
    }
}

fn include_monster(sim: &Sim, actor: &Combatant, viewer: i64, now: i64) -> bool {
    if actor
        .species()
        .is_some_and(crate::game::combat::raid::DragonRaid::handles)
    {
        return true;
    }
    let definition = actor
        .species()
        .and_then(|species| sim.catalogs.combat.monster(species));
    let has_basic = definition.is_some_and(|definition| !definition.basic.is_empty());
    let impact = actions::cast_action(actor).is_some_and(|action| now < action.commit_tick as i64);
    let damaged = actor.hp != actor.original_max_hp;
    let effects = actor
        .effects
        .entries()
        .iter()
        .any(|effect| !effect.carrier && effect.effect_id != "disrupt");
    let viewer_disrupt = actor
        .effects
        .entries()
        .iter()
        .any(|effect| effect.effect_id == "disrupt" && effect.source == viewer);
    let opened = sim.chests.contains_key(&actor.id);
    has_basic || impact || damaged || effects || viewer_disrupt || opened
}

fn wire_target(sim: &Sim, target: Option<i64>) -> i64 {
    let Some(target) = target else {
        return 0;
    };
    if sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_hero())
    {
        -target
    } else {
        target
    }
}

fn effect_source(sim: &Sim, instance: &EffectInstance) -> i64 {
    if instance.wire_source != 0 {
        instance.wire_source
    } else {
        sim.combat.wire_source(instance.source)
    }
}

fn effect_views(
    sim: &Sim,
    actor: &Combatant,
    viewer: i64,
    region: &str,
) -> BTreeMap<String, EffectView> {
    let visible_effects = actor
        .effects
        .entries()
        .iter()
        .any(|instance| !instance.carrier);
    let visible_ward = actor.memory.iter().any(|memory| {
        matches!(
            memory,
            MonsterMemory::Ward { owner, .. } if *owner != 0
        )
    });
    // An opened chest keeps its lid up for everyone, also for late arrivals.
    // The despawn tick stays on the server.
    if let Some(chest) = sim.chests.get(&actor.id) {
        return BTreeMap::from([(
            "chest_open".to_string(),
            EffectView {
                count: chest.entries() as i32,
                tier: chest.tier,
                next: chest.opened as i64,
                ..Default::default()
            },
        )]);
    }
    if !visible_effects && !visible_ward {
        return BTreeMap::new();
    }
    let mut result: BTreeMap<String, EffectView> = BTreeMap::new();
    let mut disruption: BTreeMap<i64, EffectView> = BTreeMap::new();
    for instance in actor.effects.entries() {
        if instance.carrier {
            continue;
        }
        if instance.effect_id == "disrupt" {
            let view = disruption.entry(instance.wire_source).or_default();
            view.count = view.count.saturating_add(instance.stacks);
            view.tier = view.tier.max(instance.tier);
            view.end = view.end.max(instance.expires_tick as i64);
            view.source = instance.wire_source;
            continue;
        }
        if instance.scope == StackScope::PerSource
            && let Some(view) = result.get_mut(&instance.effect_id)
        {
            view.count = view.count.saturating_add(instance.stacks);
            view.tier = view.tier.max(instance.tier);
            view.end = view.end.max(instance.expires_tick as i64);
            view.next = 0;
            view.absorbed = 0;
            view.source = 0;
        } else {
            result.insert(
                instance.effect_id.clone(),
                EffectView {
                    count: instance.stacks,
                    tier: instance.tier,
                    source: effect_source(sim, instance),
                    absorbed: instance.absorbed,
                    end: instance.expires_tick as i64,
                    next: instance.next_tick as i64,
                },
            );
        }
    }
    if !disruption.is_empty() {
        let visible_to_all = actor.id == viewer || region == "arena";
        if visible_to_all && disruption.len() == 1 {
            if let Some(view) = disruption.into_values().next() {
                result.insert("disrupt".to_string(), view);
            }
        } else if actor.id == viewer {
            let mut marks = EffectView::default();
            for view in disruption.values() {
                marks.count = marks.count.saturating_add(view.count);
                marks.tier = marks.tier.max(view.tier);
                marks.end = marks.end.max(view.end);
            }
            result.insert("disrupt".to_string(), marks);
        } else if let Some(view) = disruption.remove(&viewer) {
            result.insert("disrupt".to_string(), view);
        }
    }
    if let Some(MemoryWard {
        collector,
        owner,
        end_tick,
        seals,
    }) = actor.memory.iter().find_map(|memory| match memory {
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
    }) {
        if owner != 0 {
            let key = if collector {
                "blood_contract"
            } else {
                "sun_seal"
            };
            result.insert(
                key.to_string(),
                EffectView {
                    count: 3 - seals,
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
