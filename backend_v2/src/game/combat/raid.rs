//! Shared DragonRaid state and the obsidian ward rules.
//!
//! The raid is one world-wide clock with casts keyed by the dragon actor id.
//! Casts are not action states: Java keeps them beside the action lifecycle
//! and exposes them through the monster frame.

use std::collections::{BTreeMap, BTreeSet};

use crate::game::combat::monsters;

use crate::game::combat::state::world::CombatWorld;
use crate::game::services::world::World;

pub const BOSS: &str = "black_dragon";
pub const RAID_SIZE: usize = 10;
pub const COOLDOWN_MS: i64 = 30 * 60_000;
pub const WARD_MESSAGE: &str = "The obsidian ward shatters!";

#[derive(Debug, Clone)]
pub struct RaidCast {
    pub key: String,
    pub victim: i64,
    pub start: u64,
    pub end: u64,
    pub reach: f64,
    pub yaw: f64,
    pub impact: u64,
}

#[derive(Debug, Clone, Default)]
pub struct DragonRaid {
    pub casts: BTreeMap<i64, RaidCast>,
    pub resolved: BTreeSet<i64>,
    pub contributors: BTreeMap<i64, u64>,
    pub ward_broken: bool,
    /// Wall-clock milliseconds from the shared `raid_clock` row.
    pub ready_ms: i64,
    pub casts_counted: BTreeMap<i64, i32>,
    /// Last tick on which the raid turn ran for an actor. Effect application
    /// can request another think event while the raid chain is already alive.
    pub turns: BTreeMap<i64, u64>,
}

/// Shared `m.impact > 0` check for the abilities whose power code clears or
/// restores a monster windup.
pub fn monster_winding(world: &CombatWorld, actor: i64, now: u64) -> bool {
    if world.raid.winding(actor) {
        return true;
    }
    world.actor(actor).is_some_and(|target| {
        crate::game::combat::core::actions::cast_action(target).is_some_and(|action| {
            !action.resolved && !action.interrupted && action.resolve_tick >= now
        })
    })
}

impl DragonRaid {
    pub fn handles(species: &str) -> bool {
        species == BOSS || species.starts_with("black_dragon_brood_")
    }

    pub fn is_boss(species: &str) -> bool {
        species == BOSS
    }

    pub fn is_brood(species: &str) -> bool {
        species.starts_with("black_dragon_brood_")
    }

    /// Java `m.impact > 0`, the condition that treats the monster as winding
    /// up an attack for interruption and status effects.
    pub fn winding(&self, actor: i64) -> bool {
        self.casts
            .get(&actor)
            .is_some_and(|cast| cast.impact > 0 && cast.end > cast.start)
    }

    /// Clear a raid cast impact. Returns true when there was an impact to
    /// clear, which is Java's `winding` snapshot before the clear.
    pub fn clear_impact(&mut self, actor: i64) -> bool {
        let Some(cast) = self.casts.get_mut(&actor) else {
            return false;
        };
        let was = cast.impact > 0 && cast.end > cast.start;
        cast.impact = 0;
        was
    }

    /// Drop casts and contributors that no longer belong to this lair state.
    pub fn refresh(&mut self, live: &BTreeSet<i64>, lair_awake: bool, boss_alive: bool) {
        self.casts.retain(|id, _| live.contains(id));
        self.resolved.retain(|id| live.contains(id));
        self.casts_counted.retain(|id, _| live.contains(id));
        self.turns.retain(|id, _| live.contains(id));
        if !lair_awake || !boss_alive {
            self.contributors.clear();
            self.ward_broken = false;
        }
    }

    pub fn record_attacker(&mut self, hero: i64, hero_hp: i32, target_species: &str, now: u64) {
        if !self.ward_broken && hero_hp > 0 && target_species == BOSS {
            self.contributors.insert(hero, now);
        }
    }
}

/// Apply the raid damage rules after target defense and absorption, before
/// the generic health floor. Returns the damage Java would pass to `hit`.
pub fn adjust_damage(
    world: &mut CombatWorld,
    navigation: &World,
    now: u64,
    source: i64,
    target: i64,
    mut amount: i32,
    direct: bool,
) -> i32 {
    let Some(target_species) = world
        .actor(target)
        .and_then(|actor| actor.species().map(str::to_string))
    else {
        return amount;
    };
    if target_species != BOSS {
        return amount;
    }
    if !direct {
        amount = amount.min(90);
    }
    if world.raid.ward_broken {
        return amount;
    }
    let (target_hp, target_original, target_region) = match world.actor(target) {
        Some(actor) => (
            actor.hp,
            actor.original_max_hp,
            actor.region.clone().unwrap_or_default(),
        ),
        None => return amount,
    };
    if direct && amount > 0 {
        world.raid.record_attacker(
            source,
            world.actor(source).map_or(0, |actor| actor.hp),
            &target_species,
            now,
        );
    }
    if target_hp - amount > target_original / 10 {
        return amount;
    }

    let lair = target_region == "dragon_lair";
    let CombatWorld { actors, raid, .. } = world;
    raid.contributors.retain(|hero_id, recorded| {
        let Some(hero) = actors.get(hero_id) else {
            return false;
        };
        if !hero.is_hero()
            || hero.dead
            || hero.hp <= 0
            || hero.region.as_deref() != Some(target_region.as_str())
            || now.saturating_sub(*recorded) > 6000
        {
            return false;
        }
        if lair
            && monsters::live_position(navigation, hero).is_none_or(|point| !in_lair_chamber(point))
        {
            return false;
        }
        true
    });
    if raid.contributors.len() >= RAID_SIZE {
        raid.ward_broken = true;
        for hero in actors.values_mut() {
            if hero.is_hero() && hero.region.as_deref() == Some(target_region.as_str()) {
                hero.message = WARD_MESSAGE.to_string();
            }
        }
        return amount;
    }
    if direct
        && let Some(hero) = actors.get_mut(&source)
        && hero.is_hero()
    {
        hero.message = format!(
            "Obsidian ward \u{b7} {}/{} living attackers in the chamber within 60s",
            raid.contributors.len(),
            RAID_SIZE
        );
    }
    (target_hp - target_original / 10).max(0)
}

/// Java `MonsterPopulation.inLairChamber`.
pub fn in_lair_chamber(point: crate::game::models::nav::Point) -> bool {
    point.y < 34936
}

/// Derive the private item timing power for a raid monster. Java builds
/// `m.power = base_power + skill_power` from the combat private item and the model's
/// skill_power stat once at construction.
pub fn power(
    species: &str,
    definition: &crate::content::combat::MonsterDef,
    monsters: &crate::content::monsters::MonsterCatalog,
) -> i32 {
    if definition.innate_power > 0 {
        return definition.innate_power + definition.skill_power;
    }
    let base = monsters
        .build(species)
        .and_then(|build| {
            build
                .items_usable_in_combat
                .iter()
                .find_map(|name| monsters.private_item(name))
        })
        .and_then(|item| item.base_power)
        .unwrap_or(0);
    base + definition.skill_power
}
