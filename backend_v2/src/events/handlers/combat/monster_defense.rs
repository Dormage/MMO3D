//! Damage interception for monster contracts, seals, and prisons.

use crate::events::{CombatEvent, Event};
use crate::game::combat::core::damage::DamageResult;
use crate::game::combat::core::geometry::distance;
use crate::game::combat::core::{effects, time};
use crate::game::combat::monsters;
use crate::game::combat::state::action::{DamageOrigin, DamageSpec};
use crate::game::combat::state::effect::{EffectApply, EffectRemoval};
use crate::game::combat::state::monster::MonsterMemory;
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
    pub blocked: bool,
    pub events: Vec<Event>,
    pub after: AfterDamage,
}

impl Gate {
    /// A blocked hit does not enter the damage pipeline. Java returns from
    /// the ward or prison branch before `mitigate`, hit-taken effects, and the
    /// `hit` presentation.
    pub fn blocks(&self) -> bool {
        self.blocked
    }
}

impl Default for Gate {
    fn default() -> Self {
        Self {
            floor: None,
            discard: false,
            blocked: false,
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
    sim: &'a Sim,
    source: i64,
    target: i64,
    owner: i64,
    now: u64,
    end_tick: u64,
    start_tick: Option<u64>,
    minimum_elapsed: Option<u64>,
    owner_range: Option<f64>,
    source_range: Option<f64>,
}

fn source_can_break(check: BreakCheck<'_>) -> bool {
    let BreakCheck {
        sim,
        source,
        target,
        owner,
        now,
        end_tick,
        start_tick,
        minimum_elapsed,
        owner_range,
        source_range,
    } = check;
    if now >= end_tick {
        return false;
    }
    if let (Some(start), Some(elapsed)) = (start_tick, minimum_elapsed)
        && start.saturating_add(elapsed) > now
    {
        return false;
    }
    let world = &sim.combat;
    let catalog = &sim.catalogs.combat;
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
    if target_actor.hp <= 0 || target_actor.has_tag(catalog, "stealth") {
        return false;
    }
    if let Some(owner_range) = owner_range {
        let (Some(owner_point), Some(target_point)) = (
            monsters::live_position(&sim.world, owner_actor),
            monsters::live_position(&sim.world, target_actor),
        ) else {
            return false;
        };
        if distance(owner_point, target_point) > owner_range {
            return false;
        }
    }
    if source_range
        .is_some_and(|range| !monsters::within_reach(&sim.world, source_actor, target_actor, range))
    {
        return false;
    }
    true
}

fn notify_nearby(
    sim: &mut Sim,
    monster: i64,
    source: Option<i64>,
    direct_message: &str,
    ally_message: &str,
) {
    let Some(monster_point) = sim
        .combat
        .actor(monster)
        .and_then(|actor| monsters::live_position(&sim.world, actor))
    else {
        return;
    };
    let ids: Vec<i64> = sim
        .combat
        .actors
        .values()
        .filter(|actor| actor.is_hero())
        .filter(|actor| {
            monsters::live_position(&sim.world, actor)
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
        if let Some(actor) = sim.combat.actor_mut(id) {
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
    let original = sim
        .combat
        .actor(target)
        .map_or(definition.health, |actor| actor.original_max_hp);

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
                    sim,
                    source,
                    target,
                    owner,
                    now,
                    end_tick,
                    start_tick: None,
                    minimum_elapsed: None,
                    owner_range: Some(16.0),
                    source_range: Some(14.0),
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
                floor: None,
                discard: false,
                blocked: true,
                events: Vec::new(),
                after: AfterDamage::None,
            };
        }
        let limit = threshold(original, seals);
        return Gate {
            floor: Some(limit),
            discard: !direct || !source_alive,
            blocked: false,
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
                    sim,
                    source,
                    target,
                    owner: prisoner,
                    now,
                    end_tick,
                    start_tick: Some(end_tick.saturating_sub(time::duration_ticks(
                        definition.bone_prison_ms,
                    ))),
                    minimum_elapsed: Some(50),
                    owner_range: None,
                    source_range: None,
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
                        floor: None,
                        discard: false,
                        blocked: true,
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
                floor: None,
                discard: false,
                blocked: true,
                events: Vec::new(),
                after: AfterDamage::None,
            };
        }
        if seals < 3 {
            return Gate {
                floor: Some(threshold(original, seals)),
                discard: false,
                blocked: false,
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
            let boss = definition.seal_name();
            let direct_message = if definition.collector {
                format!("Blood contract! An ally must strike {boss}.")
            } else {
                format!("Sun seal! Another player must strike {boss}.")
            };
            let ally_message = if definition.collector {
                format!("Strike {boss} to void the contract!")
            } else {
                format!("Strike {boss} to break the sun seal!")
            };
            notify_nearby(
                sim,
                target,
                Some(source),
                &direct_message,
                &ally_message,
            );
            Vec::new()
        }
        AfterDamage::Prison => {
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
            let mut events = super::cancel_requested::cancel(sim, source);
            sim.world.stop(source, now as i64);
            let boss = definition.seal_name();
            let direct_message = format!("Bone prison! An ally must strike {boss}.");
            let ally_message = format!("Strike {boss} to free your ally!");
            notify_nearby(
                sim,
                target,
                Some(source),
                &direct_message,
                &ally_message,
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
