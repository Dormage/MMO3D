//! Damage interception for monster contracts, seals, and prisons.

use crate::events::{CombatEvent, Event};
use crate::game::combat::core::damage::DamageResult;
use crate::game::combat::core::geometry::{distance, in_range};
use crate::game::combat::core::{actions, effects, time};
use crate::game::combat::state::action::{DamageOrigin, DamageSpec};
use crate::game::combat::state::effect::{EffectApply, EffectRemoval};
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::combat::state::world::CombatWorld;
use crate::sim::state::Sim;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum AfterDamage {
    None,
    Ward,
    Prison,
}

pub(super) struct Gate {
    pub floor: Option<i32>,
    pub discard: bool,
    pub events: Vec<Event>,
    pub after: AfterDamage,
}

impl Default for Gate {
    fn default() -> Self {
        Self {
            floor: None,
            discard: false,
            events: Vec::new(),
            after: AfterDamage::None,
        }
    }
}

pub(super) fn is_direct(spec: &DamageSpec) -> bool {
    matches!(spec.origin, DamageOrigin::Ability { .. })
        && !spec
            .tags
            .iter()
            .any(|tag| tag == "bonus" || tag == "dot" || tag == "passive")
}

fn ward_memory(actor: &crate::game::combat::state::actor::Combatant) -> Option<(i64, u64, i32)> {
    actor.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Ward {
            owner,
            end_tick,
            seals,
        } => Some((*owner, *end_tick, *seals)),
        _ => None,
    })
}

fn set_ward(
    actor: &mut crate::game::combat::state::actor::Combatant,
    owner: i64,
    end_tick: u64,
    seals: i32,
) {
    for memory in &mut actor.memory {
        if matches!(memory, MonsterMemory::Ward { .. }) {
            *memory = MonsterMemory::Ward {
                owner,
                end_tick,
                seals,
            };
            return;
        }
    }
}

fn prison_memory(actor: &crate::game::combat::state::actor::Combatant) -> Option<(i64, u64, i32)> {
    actor.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Prison {
            target,
            end_tick,
            seals,
        } => Some((*target, *end_tick, *seals)),
        _ => None,
    })
}

fn set_prison(
    actor: &mut crate::game::combat::state::actor::Combatant,
    target: i64,
    end_tick: u64,
    seals: i32,
) {
    for memory in &mut actor.memory {
        if matches!(memory, MonsterMemory::Prison { .. }) {
            *memory = MonsterMemory::Prison {
                target,
                end_tick,
                seals,
            };
            return;
        }
    }
}

fn threshold(original: i32, seals: i32) -> i32 {
    match seals {
        0 => original * 2 / 3,
        1 => original / 3,
        _ => 1,
    }
}

struct BreakCheck<'a> {
    world: &'a CombatWorld,
    catalog: &'a crate::content::combat::CombatCatalog,
    source: i64,
    target: i64,
    owner: i64,
    now: u64,
    end_tick: u64,
    minimum_elapsed: Option<u64>,
}

fn source_can_break(check: BreakCheck<'_>) -> bool {
    let BreakCheck {
        world,
        catalog,
        source,
        target,
        owner,
        now,
        end_tick,
        minimum_elapsed,
    } = check;
    if now >= end_tick {
        return false;
    }
    if let Some(elapsed) = minimum_elapsed
        && end_tick.saturating_sub(elapsed) > now
    {
        return false;
    }
    let Some(source_actor) = world.actor(source) else {
        return false;
    };
    if source_actor.hp <= 0 || source_actor.controlled(catalog) || source == owner {
        return false;
    }
    let Some(owner_actor) = world.actor(owner) else {
        return false;
    };
    if owner_actor.hp <= 0 {
        return false;
    }
    let Some(target_actor) = world.actor(target) else {
        return false;
    };
    let (Some(source_point), Some(target_point), Some(owner_point)) =
        (source_actor.point, target_actor.point, owner_actor.point)
    else {
        return false;
    };
    distance(owner_point, target_point) <= 16.0
        && in_range(source_point, target_point, target_actor.radius, 14.0)
}

fn notify_nearby(
    world: &mut CombatWorld,
    monster: i64,
    source: Option<i64>,
    direct_message: &str,
    ally_message: &str,
) {
    let Some(monster_point) = world.actor(monster).and_then(|actor| actor.point) else {
        return;
    };
    let ids: Vec<i64> = world
        .actors
        .values()
        .filter(|actor| actor.is_hero() && actor.hp > 0)
        .filter(|actor| {
            actor
                .point
                .is_some_and(|point| distance(point, monster_point) < 22.0)
        })
        .map(|actor| actor.id)
        .collect();
    for id in ids {
        let message = if Some(id) == source {
            direct_message
        } else {
            ally_message
        };
        if let Some(actor) = world.actor_mut(id) {
            actor.message = message.to_string();
        }
    }
}

fn apply_bone_prison(
    catalog: &crate::content::combat::CombatCatalog,
    monster: i64,
    target: i64,
    tier: i32,
) -> Option<Event> {
    let definition = catalog.effect("bone_prison")?;
    Some(Event::Combat(CombatEvent::EffectApplyRequested {
        apply: EffectApply::from_definition(
            definition,
            monster,
            target,
            tier,
            1,
            time::duration_ticks(definition.duration_ms),
            time::period_ticks(definition.period_ms),
        ),
    }))
}

pub(super) fn before_damage(
    sim: &mut Sim,
    source: i64,
    target: i64,
    now: u64,
    direct: bool,
) -> Gate {
    let Some(definition) = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.species())
        .and_then(|species| sim.catalogs.combat.monster(species))
        .cloned()
    else {
        return Gate::default();
    };
    if !sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster())
    {
        return Gate::default();
    }
    let source_alive = sim.combat.actor(source).is_some_and(|actor| actor.hp > 0);

    if definition.ward_ms > 0
        && let Some((owner, end_tick, seals)) = sim.combat.actor(target).and_then(ward_memory)
        && seals < 3
    {
        let source_is_hero = sim
            .combat
            .actor(source)
            .is_some_and(|actor| actor.is_hero());
        if owner != 0 {
            let broken = direct
                && source_is_hero
                && source_can_break(BreakCheck {
                    world: &sim.combat,
                    catalog: &sim.catalogs.combat,
                    source,
                    target,
                    owner,
                    now,
                    end_tick,
                    minimum_elapsed: None,
                });
            if broken {
                if let Some(actor) = sim.combat.actor_mut(target) {
                    set_ward(actor, 0, 0, seals + 1);
                }
                let text = format!(
                    "{}{}/3",
                    if definition.collector {
                        "Contract voided! "
                    } else {
                        "Sun seal broken! "
                    },
                    seals + 1
                );
                for id in [source, owner] {
                    if let Some(actor) = sim.combat.actor_mut(id) {
                        actor.message = text.clone();
                    }
                }
                return Gate::default();
            }
            return Gate {
                floor: sim.combat.actor(target).map(|actor| actor.hp.max(0)),
                discard: true,
                events: Vec::new(),
                after: AfterDamage::None,
            };
        }
        let limit = threshold(definition.health, seals);
        return Gate {
            floor: Some(limit),
            discard: !direct || !source_alive,
            events: Vec::new(),
            after: AfterDamage::Ward,
        };
    }

    if definition.bone_prison_ms > 0
        && let Some((prisoner, end_tick, seals)) = sim.combat.actor(target).and_then(prison_memory)
    {
        if prisoner != 0 {
            let broken = direct
                && source_can_break(BreakCheck {
                    world: &sim.combat,
                    catalog: &sim.catalogs.combat,
                    source,
                    target,
                    owner: prisoner,
                    now,
                    end_tick,
                    minimum_elapsed: Some(50),
                });
            if broken {
                let catalog = sim.catalogs.combat.clone();
                let mut events = Vec::new();
                let effect_id = sim
                    .combat
                    .actor(prisoner)
                    .and_then(|actor| actor.effects.find_by_key("bone_prison"))
                    .map(|effect| effect.id);
                if let Some(instance) = effect_id {
                    events.extend(effects::remove(
                        &mut sim.combat,
                        &catalog,
                        prisoner,
                        instance,
                        EffectRemoval::Cleansed,
                    ));
                }
                let next_seals = seals + 1;
                if let Some(actor) = sim.combat.actor_mut(target) {
                    set_prison(actor, 0, 0, next_seals);
                }
                if let Some(actor) = sim.combat.actor_mut(prisoner) {
                    actor.message = "Bone prison shattered!".to_string();
                }
                return if next_seals < 3 {
                    Gate {
                        floor: sim.combat.actor(target).map(|actor| actor.hp.max(0)),
                        discard: true,
                        events,
                        after: AfterDamage::None,
                    }
                } else {
                    Gate {
                        events,
                        ..Gate::default()
                    }
                };
            }
            return Gate {
                floor: sim.combat.actor(target).map(|actor| actor.hp.max(0)),
                discard: true,
                events: Vec::new(),
                after: AfterDamage::None,
            };
        }
        if seals < 3 {
            return Gate {
                floor: Some(threshold(definition.health, seals)),
                discard: !source_alive,
                events: Vec::new(),
                after: AfterDamage::Prison,
            };
        }
    }
    Gate::default()
}

pub(super) fn after_damage(
    sim: &mut Sim,
    source: i64,
    target: i64,
    now: u64,
    direct: bool,
    after: AfterDamage,
    result: &DamageResult,
) -> Vec<Event> {
    if !result.floor_triggered {
        return Vec::new();
    }
    let Some(definition) = sim
        .combat
        .actor(target)
        .and_then(|actor| actor.species())
        .and_then(|species| sim.catalogs.combat.monster(species))
        .cloned()
    else {
        return Vec::new();
    };
    let source_alive = sim.combat.actor(source).is_some_and(|actor| actor.hp > 0);
    match after {
        AfterDamage::None => Vec::new(),
        AfterDamage::Ward => {
            if !direct || !source_alive {
                return Vec::new();
            }
            let Some((owner, _end_tick, seals)) = sim.combat.actor(target).and_then(ward_memory)
            else {
                return Vec::new();
            };
            if owner != 0 || seals >= 3 {
                return Vec::new();
            }
            let end_tick = now + time::duration_ticks(definition.ward_ms);
            if let Some(actor) = sim.combat.actor_mut(target) {
                set_ward(actor, source, end_tick, seals);
            }
            let direct_message = if definition.collector {
                "Blood contract! An ally must strike Veyl."
            } else {
                "Sun seal! Another player must strike the boss."
            };
            let ally_message = if definition.collector {
                "Strike Veyl to void the contract!"
            } else {
                "Strike the boss to break the sun seal!"
            };
            notify_nearby(
                &mut sim.combat,
                target,
                Some(source),
                direct_message,
                ally_message,
            );
            Vec::new()
        }
        AfterDamage::Prison => {
            if !source_alive || result.lethal {
                return Vec::new();
            }
            let Some((prisoner, _end_tick, seals)) =
                sim.combat.actor(target).and_then(prison_memory)
            else {
                return Vec::new();
            };
            if prisoner != 0 || seals >= 3 {
                return Vec::new();
            }
            let duration = time::duration_ticks(definition.bone_prison_ms);
            let end_tick = now + duration;
            if let Some(actor) = sim.combat.actor_mut(target) {
                set_prison(actor, source, end_tick, seals);
            }
            let mut events = Vec::new();
            if let Some(action_id) = sim
                .combat
                .actor(source)
                .and_then(|actor| actor.action.as_ref())
                .map(|action| action.id)
            {
                events.extend(actions::interrupt(sim, source, action_id, "bone_prison"));
            }
            if let Some(actor) = sim.combat.actor_mut(source) {
                actor.message = "Bone prison! An ally must strike Ossivar.".to_string();
            }
            notify_nearby(
                &mut sim.combat,
                target,
                Some(source),
                "Bone prison! An ally must strike Ossivar.",
                "Strike Ossivar to free your ally!",
            );
            if let Some(event) =
                apply_bone_prison(&sim.catalogs.combat, target, source, definition.innate_tier)
            {
                events.push(event);
            }
            events
        }
    }
}
