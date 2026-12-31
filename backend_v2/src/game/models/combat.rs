//! Combat state shared by heroes, monsters, and the regional battles.
//!
//! This is a port of the data model in Java `Battle`. The service methods that
//! turn these values over live in `game::services::battle`.

use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::sync::Arc;

use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::content::items::ItemCatalog;
use crate::content::monsters::MonsterCatalog;
use crate::game::models::inventory::{Bag, BagItem, Inventory};
use crate::game::models::nav::Point;
use crate::game::services::gathering::GatheringState;
use crate::protocol::messages::roster::SharedRoster;

pub const STEP_TICKS: i64 = 5;
pub const SLOTS: [&str; 7] = [
    "main_hand",
    "main_hand",
    "off_hand",
    "helmet",
    "chest",
    "legs",
    "boots",
];
/// A hero without any gear. Items add to these.
pub const BASE_STATS: [(&str, i32); 5] = [
    ("max_hp", 200),
    ("attack_power", 10),
    ("skill_power", 10),
    ("defense", 10),
    ("base_regen", 1),
];
/// Attack speed in percent, 100 without gear. The flat `combat_speed` of the
/// worn items counts first, then `combat_speed_percent` multiplies it.
pub fn attack_speed(flat: i32, percent: i32) -> i32 {
    ((100 + flat).max(10) * (100 + percent).max(10) / 100).max(10)
}

pub const STACKS: [i32; 7] = [0, 2, 3, 4, 5, 6, 8];
pub const SHIELDS: [&str; 4] = [
    "tower_bubble",
    "patch_up_shield",
    "guardian_shield",
    "bulwark_shield",
];
pub const SOFT_DEBUFFS: [&str; 28] = [
    "guard_cut",
    "torn_guard",
    "bleed",
    "deep_wound",
    "shattered_defense",
    "rattled",
    "impale_slow",
    "lunge_slow",
    "crystal_shatter",
    "crystal_shatter_empowered",
    "chilled",
    "aimed_slow",
    "piercing_slow",
    "wall_slow",
    "exposed",
    "heel_crush",
    "boot_charge",
    "brookglass_step",
    "ironroot_bind",
    "poison_stack",
    "trident_slow",
    "spear_slow",
    "damage_weakened",
    "curse_dot",
    "life_decay",
    "burn",
    "bow_slow_stack",
    "disrupt",
];

#[derive(Debug, Clone, Default)]
pub struct Effect {
    pub count: i32,
    pub tier: i32,
    pub source: i64,
    pub absorbed: i32,
    pub end: i64,
    pub next: i64,
    pub order: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct SourceEffect {
    pub key: String,
    pub source: i64,
}

/// Shared actor state. Heroes and monsters both embed one of these.
#[derive(Debug, Clone)]
pub struct Unit {
    pub id: i64,
    pub source: i64,
    pub hp: i32,
    pub max: i32,
    pub original: i32,
    pub impact: i64,
    pub effect_sequence: u64,
    pub radius: f64,
    pub next_attack: i64,
    pub effects: BTreeMap<String, Effect>,
    pub sourced: IndexMap<SourceEffect, Effect>,
    pub disruption: HashMap<i64, Effect>,
}

impl Unit {
    pub fn new(id: i64, hp: i32) -> Self {
        Self {
            id,
            source: id,
            hp,
            max: hp,
            original: hp,
            impact: 0,
            effect_sequence: 0,
            radius: 0.4,
            next_attack: 0,
            effects: BTreeMap::new(),
            sourced: IndexMap::new(),
            disruption: HashMap::new(),
        }
    }

    pub fn clear_effects(&mut self) {
        self.effects.clear();
        self.sourced.clear();
        self.disruption.clear();
    }

    pub fn source_id(&self) -> i64 {
        self.source
    }

    pub fn disrupt_stacks(&self) -> i32 {
        self.disruption.values().map(|mark| mark.count).sum()
    }

    pub fn consume_disrupt(&mut self) {
        self.disruption.retain(|_, mark| {
            mark.count -= 1;
            mark.count > 0
        });
    }

    pub fn count(&self, key: &str) -> i32 {
        if per_source(key) {
            self.sourced
                .iter()
                .filter(|(mark, _)| mark.key == key)
                .map(|(_, effect)| effect.count)
                .sum()
        } else {
            self.effects.get(key).map_or(0, |effect| effect.count)
        }
    }

    pub fn take(&mut self, key: &str) -> i32 {
        let count = self.count(key);
        if per_source(key) {
            self.sourced.retain(|mark, _| mark.key != key);
        } else {
            self.effects.remove(key);
        }
        count
    }

    pub fn update_maximum(&mut self) {
        let percent = (100 - 8 * self.count("life_decay")).max(0);
        self.max = (self.original * percent / 100).max(1);
        self.hp = self.hp.min(self.max);
    }

    pub fn heal(&mut self, amount: i32) {
        if self.hp > 0 {
            self.hp = (self.hp + amount).min(self.max);
        }
    }
}

pub fn per_source(key: &str) -> bool {
    matches!(
        key,
        "curse_dot"
            | "bleed"
            | "burn"
            | "poison_stack"
            | "rattled"
            | "guard_cut"
            | "torn_guard"
            | "shattered_defense"
            | "life_decay"
    )
}

pub fn period(key: &str) -> i64 {
    if key == "curse_dot" {
        300
    } else if key == "ramp_run" {
        50
    } else {
        100
    }
}

pub fn distance(a: Point, b: Point) -> f64 {
    let height = a.height as i64 - b.height as i64;
    let horizontal = a.horizontal().distance_squared(b.horizontal());
    (((horizontal + height * height) as f64).sqrt()) / 1000.0
}

pub fn base_key(key: &str) -> String {
    let mut value = key.to_string();
    if let Some(index) = value.rfind("_t") {
        let suffix = &value[index + 2..];
        if suffix.len() == 1 && matches!(suffix.as_bytes()[0], b'1'..=b'6') {
            value.truncate(index);
        }
    }
    value
}

pub fn key_tier(key: &str) -> i32 {
    if key.ends_with("attack") {
        1
    } else {
        key.chars()
            .last()
            .and_then(|character| character.to_digit(10))
            .map_or(0, |digit| digit as i32)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Cast {
    pub slot: usize,
    pub key: String,
    pub victim: i64,
    pub start: i64,
    pub end: i64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Saved {
    #[serde(default)]
    pub hp: i32,
    #[serde(default)]
    pub revive: i64,
    #[serde(default)]
    pub gcd: i64,
    #[serde(default, rename = "nextAttack")]
    pub next_attack: i64,
    pub cooldown: BTreeMap<i64, i64>,
    #[serde(default, rename = "engagedUntil")]
    pub engaged_until: i64,
    #[serde(default)]
    pub aggressive: bool,
}

#[derive(Debug, Clone)]
pub struct Hero {
    pub id: i64,
    pub unit: Unit,
    pub name: String,
    pub worn: BTreeMap<String, BagItem>,
    pub stats: BTreeMap<String, i32>,
    pub inspected: i64,
    pub target: i64,
    pub dx: i32,
    pub dz: i32,
    pub opponent: i64,
    pub pending_skill: usize,
    pub manual: bool,
    pub has_heading: bool,
    pub execution_at: i64,
    pub heading_tick: i64,
    pub committed: bool,
    pub invited: bool,
    pub expires: i64,
    pub party: Option<u64>,
    pub engaged_until: i64,
    pub aggressive: bool,
    pub foes: BTreeMap<i64, i64>,
    pub duel_start: Option<Point>,
    pub duel_ready: i64,
    pub gcd: i64,
    pub revive: i64,
    pub route: i64,
    pub rest: i64,
    pub next_stride: i64,
    pub cooldowns: BTreeMap<i64, i64>,
    pub cast: Option<Cast>,
    pub message: String,
    pub loot: bool,
}

impl Hero {
    pub fn new(id: i64, inventory: &Inventory, items: &ItemCatalog) -> Self {
        let unit = Unit::new(id, 500);
        let mut hero = Self {
            id,
            unit,
            name: String::new(),
            worn: BTreeMap::new(),
            stats: BTreeMap::new(),
            inspected: 0,
            target: 0,
            dx: 0,
            dz: 1,
            opponent: 0,
            pending_skill: 0,
            manual: false,
            has_heading: false,
            execution_at: 0,
            heading_tick: 0,
            committed: false,
            invited: false,
            expires: 0,
            party: None,
            engaged_until: 0,
            aggressive: false,
            foes: BTreeMap::new(),
            duel_start: None,
            duel_ready: 0,
            gcd: 0,
            revive: 0,
            route: 0,
            rest: 0,
            next_stride: 0,
            cooldowns: BTreeMap::new(),
            cast: None,
            message: String::new(),
            loot: false,
        };
        hero.equip(&inventory.bag, items, 0);
        hero.unit.hp = hero.unit.max;
        hero
    }

    pub fn combat(&self, tick: i64) -> u8 {
        if tick >= self.engaged_until {
            0
        } else if self.aggressive {
            2
        } else {
            1
        }
    }

    pub fn engage(&mut self, foe: i64, attack: bool, tick: i64) {
        self.aggressive = attack || self.combat(tick) == 2;
        self.engaged_until = tick + if self.aggressive { 1500 } else { 1000 };
        self.foes.insert(foe, self.engaged_until);
    }

    pub fn disengage(&mut self) {
        self.engaged_until = 0;
        self.foes.clear();
    }

    pub fn active(&self) -> bool {
        self.duel_start.is_some()
    }

    pub fn controlled(&self) -> bool {
        self.unit.count("bone_prison")
            + self.unit.count("bonk_stun")
            + self.unit.count("aspis_stun")
            > 0
    }

    pub fn rooted(&self) -> bool {
        self.controlled() || self.unit.count("nature_root") > 0
    }

    pub fn executing(&self, tick: i64) -> bool {
        self.cast
            .as_ref()
            .is_some_and(|_| tick >= self.execution_at)
    }

    pub fn save(&self, now: i64) -> String {
        let offset = crate::clock::now_ms() / 10 - now;
        let cooldown = self
            .cooldowns
            .iter()
            .filter(|(_, end)| **end > now)
            .map(|(uid, end)| (*uid, *end + offset))
            .collect();
        serde_json::to_string(&Saved {
            hp: self.unit.hp,
            revive: if self.unit.hp == 0 {
                self.revive + offset
            } else {
                0
            },
            gcd: if self.gcd > now { self.gcd + offset } else { 0 },
            next_attack: if self.unit.next_attack > now {
                self.unit.next_attack + offset
            } else {
                0
            },
            cooldown,
            engaged_until: if self.engaged_until > now {
                self.engaged_until + offset
            } else {
                0
            },
            aggressive: self.aggressive,
        })
        .unwrap_or_default()
    }

    pub fn restore(&mut self, data: Option<&str>, now: i64) -> Result<(), String> {
        let Some(data) = data else {
            return Ok(());
        };
        let saved = serde_json::from_str::<Saved>(data)
            .map_err(|error| format!("Invalid saved combat: {error}"))?;
        let offset = crate::clock::now_ms() / 10 - now;
        self.engaged_until = saved.engaged_until - offset;
        self.aggressive = saved.aggressive;
        self.unit.hp = saved.hp.clamp(0, self.unit.max);
        self.revive = saved.revive - offset;
        self.gcd = saved.gcd - offset;
        self.unit.next_attack = saved.next_attack - offset;
        for (uid, end) in saved.cooldown {
            let end = end - offset;
            if end > now {
                self.cooldowns.insert(uid, end);
            }
        }
        Ok(())
    }

    pub fn stat(&self, key: &str) -> i32 {
        self.stats.get(key).copied().unwrap_or(0)
    }

    pub fn attack_power(&self) -> i32 {
        let base = (self.stat("attack_power") as f64
            * (1.0 + 0.01 * self.stat("attack_power_percent") as f64))
            .round() as i32;
        let value =
            base + 2 * self.unit.count("revenge_stack") + 3 * self.unit.count("confident_shot");
        value * (100 + 5 * self.unit.count("focus_attack_power")) / 100
    }

    pub fn skill_power(&self) -> i32 {
        self.stat("skill_power")
            * (100 + 5 * self.unit.count("focus_skill_power") - 5 * self.unit.disrupt_stacks())
                .max(0)
            / 100
    }

    pub fn ring(&self, key: &str) -> bool {
        ["ring", "ring2"]
            .iter()
            .any(|slot| self.worn.get(*slot).is_some_and(|item| item.key == key))
    }

    pub fn necklace_speed(&self, family: &str) -> i32 {
        self.worn.get("neck").map_or(0, |item| {
            if item.key == format!("{family}_amulet") {
                5 * self
                    .unit
                    .count(&format!("{family}_skill_speed_t{}", item.tier))
            } else {
                0
            }
        })
    }

    pub fn neck(&self, key: &str) -> i32 {
        self.worn
            .get("neck")
            .filter(|item| item.key == key)
            .map_or(0, |item| 10 + item.tier * 5)
    }

    pub fn action(&self, slot: usize, items: &ItemCatalog) -> String {
        let Some(slot_name) = SLOTS.get(slot) else {
            return String::new();
        };
        let Some(item) = self.worn.get(*slot_name) else {
            return if slot == 0 {
                "melee_auto_attack".to_string()
            } else {
                String::new()
            };
        };
        let Some(tier) = items.gear_tier(&item.key, item.tier) else {
            return if slot == 0 {
                "melee_auto_attack".to_string()
            } else {
                String::new()
            };
        };
        if slot == 0 {
            tier.attack
                .clone()
                .unwrap_or_else(|| "melee_auto_attack".to_string())
        } else {
            tier.skill.clone().unwrap_or_default()
        }
    }

    /// Recompute stats from the bag equipment. `tick > 0` starts equip
    /// cooldowns for changed gear, matching Java.
    pub fn equip(&mut self, bag: &Bag, items: &ItemCatalog, tick: i64) {
        let latest = bag.equipment();
        self.stats.clear();
        self.stats
            .extend(BASE_STATS.map(|(stat, value)| (stat.to_string(), value)));
        for (slot, item) in &latest {
            if tick > 0
                && self.worn.get(slot).is_none_or(|worn| {
                    worn.uid != item.uid || worn.key != item.key || worn.tier != item.tier
                })
            {
                let end = tick + 500;
                self.cooldowns
                    .entry(item.uid)
                    .and_modify(|current| *current = (*current).max(end))
                    .or_insert(end);
            }
            if let Some(tier) = items.gear_tier(&item.key, item.tier) {
                for (key, value) in &tier.stats {
                    if key == "resource_type" {
                        continue;
                    }
                    let value = value.as_i64().unwrap_or(0) as i32;
                    *self.stats.entry(key.clone()).or_insert(0) += value;
                }
            }
        }
        let neck_changed = match (latest.get("neck"), self.worn.get("neck")) {
            (Some(new), Some(old)) => new.key != old.key || new.tier != old.tier,
            (None, None) => false,
            _ => true,
        };
        if neck_changed {
            self.unit.effects.retain(|key, _| {
                !key.starts_with("veilstitch_skill_speed_t")
                    && !key.starts_with("verdant_skill_speed_t")
            });
        }
        self.worn = latest;
        self.unit.original = self.stat("max_hp");
        self.unit.update_maximum();
    }

    pub fn speed(&self) -> i32 {
        (attack_speed(self.stat("combat_speed"), self.stat("combat_speed_percent"))
            + 30 * self.unit.count("flow")
            + 5 * self.unit.count("trained_shot")
            + 5 * self.unit.count("hunters_speed")
            + self.necklace_speed("veilstitch"))
        .max(10)
    }

    pub fn adjusted(&self, ms: i32) -> i64 {
        (ms as i64 * 10 / self.speed() as i64).max(0)
    }

    pub fn cooldown_ticks(&self, ms: i32) -> i64 {
        ms as i64
            * (100 + 15 * self.unit.count("rattled")
                - self.stat("cooldown_reduction_percent")
                - 5 * self.unit.count("cooldown_focus"))
            .max(10) as i64
            / 1000
    }
}

#[derive(Debug, Clone)]
pub struct Mob {
    pub id: i64,
    pub unit: Unit,
    pub species: String,
    pub point: Option<Point>,
    pub target: i64,
    pub victim: i64,
    pub reach: f64,
    pub delay: i32,
    pub interval: i32,
    pub power: i32,
    pub defense: i32,
    pub attack: i32,
    pub skill_power: i32,
    pub speed: i32,
    pub reduction: i32,
    pub windup_start: i64,
    pub basic: String,
    pub skill: String,
    pub pending: String,
    pub skills: Vec<String>,
    pub cooldowns: HashMap<String, i64>,
    pub move_bonus: i32,
    pub regen: i32,
    pub enraged_delay: i32,
    pub enraged_interval: i32,
    pub stacks: i32,
    pub innate_tier: i32,
    pub next_heal: i64,
    pub prison_ticks: i64,
    pub prison_end: i64,
    pub prisoner: i64,
    pub seals: i32,
    pub ward_ticks: i64,
    pub ward_owner: i64,
    pub nova_radius: i32,
    pub nova_power: i32,
    pub nova_delay: i32,
    pub casts: i32,
    pub ward_end: i64,
    pub nova: bool,
    pub area_event: String,
    pub on_hit: String,
    pub innate: String,
}

impl Mob {
    pub fn new(
        id: i64,
        species: &str,
        monsters: &MonsterCatalog,
        items: &ItemCatalog,
    ) -> Result<Self, String> {
        let model = monsters
            .model(species)
            .ok_or_else(|| format!("No monster model: {species}"))?;
        let build = monsters
            .build(species)
            .ok_or_else(|| format!("No monster build: {species}"))?;
        let mut equipped: HashMap<String, JsonGear> = HashMap::new();
        let mut slots: HashMap<String, i32> = HashMap::new();
        let mut stats: BTreeMap<String, i32> = BTreeMap::new();
        let mut basic = String::new();
        for name in &build.build.items {
            let mut slot = "main_hand".to_string();
            let gear = if let Some(private) = monsters.private_item(name) {
                JsonGear::from_private(private)
            } else {
                let Some((base, tier_text)) = name.rsplit_once("_t") else {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                };
                let tier: i32 = tier_text
                    .parse()
                    .map_err(|_| format!("Invalid monster loadout for {species}: {name}"))?;
                if !(1..=6).contains(&tier) {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                }
                let Some(gear_item) = items.gear_item(base) else {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                };
                slot = gear_item.slot.clone();
                let Some(tier_row) = items.gear_tier(base, tier) else {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                };
                if let Some(attack) = &tier_row.attack {
                    basic = attack.clone();
                }
                JsonGear::from_tier(&tier_row)
            };
            if gear.stats.contains_key("resource_type") {
                return Err(format!("Invalid monster loadout for {species}: {name}"));
            }
            let allowed = if slot == "ring" { 2 } else { 1 };
            let count = slots.entry(slot).or_insert(0);
            *count += 1;
            if *count > allowed {
                return Err(format!("Invalid monster loadout for {species}: {name}"));
            }
            for (key, value) in &gear.stats {
                *stats.entry(key.clone()).or_insert(0) += *value;
            }
            equipped.insert(name.clone(), gear);
        }
        let mut timing = JsonGear {
            stats: BTreeMap::new(),
            attack: None,
            skill: None,
            reach: build.reach,
            windup_ms: build.windup_ms,
            interval_ms: build.interval_ms,
            base_power: None,
            enraged_windup_ms: build.enraged_windup_ms,
            enraged_interval_ms: build.enraged_interval_ms,
            ward_ms: build.ward_ms,
            nova_radius: build.nova_radius,
            nova_power: build.nova_power,
            nova_windup_ms: build.nova_windup_ms,
            bone_prison_ms: build.bone_prison_ms,
            area_event: None,
            effect: None,
            stacks: None,
        };
        let mut innate = String::new();
        let mut innate_tier = 0;
        let mut area_event = String::new();
        let mut on_hit = String::new();
        let mut stacks = 0;
        let mut skills = Vec::new();
        for name in &build.items_usable_in_combat {
            let Some(gear) = equipped.remove(name) else {
                return Err(format!("Invalid monster loadout for {species}: {name}"));
            };
            if monsters.private_item(name).is_some() {
                timing = gear;
                innate = timing.attack.clone().unwrap_or_default();
                innate_tier = key_tier(name);
                area_event = timing.area_event.clone().unwrap_or_default();
                on_hit = timing.effect.clone().unwrap_or_default();
                stacks = timing.stacks.unwrap_or(0);
                if !on_hit.is_empty() && (monsters.ability(&on_hit).is_none() || stacks < 1) {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                }
            } else {
                let Some(action) = gear.skill.clone() else {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                };
                if monsters.ability(&action).is_none()
                    || (gear.attack.is_none() && base_key(&action) != "aspis_shield_slam")
                {
                    return Err(format!("Invalid monster loadout for {species}: {name}"));
                }
                skills.push(action);
            }
        }
        if innate.is_empty() && monsters.ability(&basic).is_none() {
            return Err(format!(
                "Invalid monster loadout for {species}: missing combat weapon"
            ));
        }
        let skill = skills.first().cloned().unwrap_or_default();
        let health = model.health.unwrap_or(500) + stats.get("max_hp").copied().unwrap_or(0);
        let mut unit = Unit::new(id, health);
        unit.source = -id;
        unit.radius = model.radius;
        let defense = (10 + stats.get("defense").copied().unwrap_or(0))
            * (100 + stats.get("defense_percent").copied().unwrap_or(0))
            / 100;
        let attack = (10 + stats.get("attack_power").copied().unwrap_or(0))
            * (100 + stats.get("attack_power_percent").copied().unwrap_or(0))
            / 100;
        let skill_power = 10 + stats.get("skill_power").copied().unwrap_or(0);
        let speed = attack_speed(
            stats.get("combat_speed").copied().unwrap_or(0),
            stats.get("combat_speed_percent").copied().unwrap_or(0),
        );
        let reach = timing.reach.unwrap_or_else(|| {
            monsters
                .ability(&basic)
                .map_or(0, |ability| ability.trigger_range()) as f64
        });
        let delay = timing.windup_ms.unwrap_or(0) / 10;
        let interval = timing.interval_ms.unwrap_or(0) / 10;
        let power = timing.base_power.unwrap_or(0) + skill_power;
        Ok(Self {
            id,
            unit,
            species: species.to_string(),
            point: None,
            target: 0,
            victim: 0,
            reach,
            delay,
            interval,
            power,
            defense,
            attack,
            skill_power,
            speed,
            reduction: stats
                .get("cooldown_reduction_percent")
                .copied()
                .unwrap_or(0),
            windup_start: 0,
            basic,
            skill,
            pending: String::new(),
            skills,
            cooldowns: HashMap::new(),
            move_bonus: stats.get("move_speed_percent").copied().unwrap_or(0),
            regen: stats.get("base_regen").copied().unwrap_or(0),
            enraged_delay: timing.enraged_windup_ms.unwrap_or(0) / 10,
            enraged_interval: timing.enraged_interval_ms.unwrap_or(0) / 10,
            stacks,
            innate_tier,
            next_heal: 0,
            prison_ticks: timing.bone_prison_ms.unwrap_or(0) as i64 / 10,
            prison_end: 0,
            prisoner: 0,
            seals: 0,
            ward_ticks: timing.ward_ms.unwrap_or(0) as i64 / 10,
            ward_owner: 0,
            nova_radius: timing.nova_radius.unwrap_or(0),
            nova_power: timing.nova_power.unwrap_or(0),
            nova_delay: timing.nova_windup_ms.unwrap_or(0) / 10,
            casts: 0,
            ward_end: 0,
            nova: false,
            area_event,
            on_hit,
            innate,
        })
    }

    pub fn collector(&self) -> bool {
        self.species == "veyl"
    }

    pub fn seal_name(&self, monsters: &MonsterCatalog) -> String {
        monsters
            .model(&self.species)
            .map_or("", |model| model.name.split(',').next().unwrap_or(""))
            .to_string()
    }

    pub fn cast_key(&self) -> String {
        if self.nova && self.species == "eclipse_seraph" {
            "crown_of_totality".to_string()
        } else if self.nova && self.species == "ossivar" {
            "bone_cathedral".to_string()
        } else if self.nova && self.species == "orivane" {
            "lantern_corona".to_string()
        } else if self.nova && self.species == "prismarch" {
            "faultline_crown".to_string()
        } else if self.nova && self.species == "rimefang" {
            "winters_maw".to_string()
        } else if self.nova && self.species == "azure_dragon" {
            "tempest_break".to_string()
        } else if self.nova {
            if self.collector() {
                "shared_tithe".to_string()
            } else {
                "eclipse_nova".to_string()
            }
        } else if self.pending.is_empty() {
            self.innate.clone()
        } else {
            self.pending.clone()
        }
    }

    pub fn unit(&self) -> &Unit {
        &self.unit
    }

    pub fn unit_mut(&mut self) -> &mut Unit {
        &mut self.unit
    }
}

/// Common shape of a public gear tier row and a private monster item.
#[derive(Debug, Clone, Default)]
struct JsonGear {
    stats: BTreeMap<String, i32>,
    attack: Option<String>,
    skill: Option<String>,
    reach: Option<f64>,
    windup_ms: Option<i32>,
    interval_ms: Option<i32>,
    base_power: Option<i32>,
    enraged_windup_ms: Option<i32>,
    enraged_interval_ms: Option<i32>,
    ward_ms: Option<i32>,
    nova_radius: Option<i32>,
    nova_power: Option<i32>,
    nova_windup_ms: Option<i32>,
    bone_prison_ms: Option<i32>,
    area_event: Option<String>,
    effect: Option<String>,
    stacks: Option<i32>,
}

impl JsonGear {
    fn stats(values: &serde_json::Map<String, Value>) -> BTreeMap<String, i32> {
        values
            .iter()
            .filter_map(|(key, value)| value.as_i64().map(|number| (key.clone(), number as i32)))
            .collect()
    }

    fn from_private(item: &crate::content::monsters::MonsterItem) -> Self {
        Self {
            stats: Self::stats(&item.stats),
            attack: Some(item.attack.clone()),
            skill: None,
            reach: item.reach,
            windup_ms: item.windup_ms,
            interval_ms: item.interval_ms,
            base_power: item.base_power,
            enraged_windup_ms: item.enraged_windup_ms,
            enraged_interval_ms: item.enraged_interval_ms,
            ward_ms: item.ward_ms,
            nova_radius: item.nova_radius,
            nova_power: item.nova_power,
            nova_windup_ms: item.nova_windup_ms,
            bone_prison_ms: item.bone_prison_ms,
            area_event: item.area_event.clone(),
            effect: item.effect.clone(),
            stacks: item.stacks,
        }
    }

    fn from_tier(tier: &crate::content::items::GearTier) -> Self {
        Self {
            stats: Self::stats(&tier.stats),
            attack: tier.attack.clone(),
            skill: tier.skill.clone(),
            ..Self::default()
        }
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct Windup {
    pub key: String,
    pub victim: i64,
    pub start: i64,
    pub end: i64,
    pub reach: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub yaw: Option<f64>,
}

#[derive(Debug, Clone, Serialize)]
pub struct Status {
    pub hp: i32,
    pub max: i32,
    pub target: i64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    pub effects: BTreeMap<String, EffectView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cast: Option<CastView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub windup: Option<Windup>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub hostile: Option<bool>,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct EffectView {
    pub count: i32,
    pub tier: i32,
    pub source: i64,
    pub absorbed: i32,
    pub end: i64,
    pub next: i64,
}

#[derive(Debug, Clone, Serialize)]
pub struct CastView {
    pub slot: usize,
    pub key: String,
    pub victim: i64,
    pub start: i64,
    pub end: i64,
}

impl From<&Effect> for EffectView {
    fn from(effect: &Effect) -> Self {
        Self {
            count: effect.count,
            tier: effect.tier,
            source: effect.source,
            absorbed: effect.absorbed,
            end: effect.end,
            next: effect.next,
        }
    }
}

impl From<&Cast> for CastView {
    fn from(cast: &Cast) -> Self {
        Self {
            slot: cast.slot,
            key: cast.key.clone(),
            victim: cast.victim,
            start: cast.start,
            end: cast.end,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CombatEvent {
    pub kind: String,
    pub from: i64,
    pub to: i64,
    pub key: String,
    pub amount: i64,
}

impl Serialize for CombatEvent {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: serde::Serializer,
    {
        (&self.kind, self.from, self.to, &self.key, self.amount).serialize(serializer)
    }
}

/// The boundary only the two duelists see. Distances are in millimetres.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct DuelArea {
    pub center: [i32; 3],
    pub radius: i32,
    /// Tick at which the viewer forfeits, or zero while inside.
    pub leave: i64,
    pub rival_leave: i64,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Frame {
    pub tick: i64,
    pub resources: Arc<Vec<GatheringState>>,
    pub heroes: BTreeMap<i64, Status>,
    pub monsters: BTreeMap<i64, Status>,
    pub events: Arc<Vec<CombatEvent>>,
    pub cooldowns: BTreeMap<String, i64>,
    pub gcd: i64,
    pub message: String,
    pub opponent: i64,
    pub invited: bool,
    pub duel: bool,
    pub duel_ready: i64,
    pub opponent_name: String,
    pub pvp: bool,
    pub inspected: i64,
    pub engagement: u8,
    pub foes: BTreeSet<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub duel_area: Option<DuelArea>,
    /// Statuses shared by the whole map. `heroes` and `monsters` then only
    /// hold the ones that are particular to this viewer.
    #[serde(skip)]
    pub shared: Option<SharedRoster>,
}

impl Frame {
    pub fn empty() -> Self {
        Self {
            tick: 0,
            resources: Arc::new(Vec::new()),
            heroes: BTreeMap::new(),
            monsters: BTreeMap::new(),
            events: Arc::new(Vec::new()),
            cooldowns: BTreeMap::new(),
            gcd: 0,
            message: String::new(),
            opponent: 0,
            invited: false,
            duel: false,
            duel_ready: 0,
            opponent_name: String::new(),
            pvp: false,
            inspected: 0,
            engagement: 0,
            foes: BTreeSet::new(),
            duel_area: None,
            shared: None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;

    fn catalogs() -> (MonsterCatalog, ItemCatalog) {
        let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
        (
            MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap(),
            ItemCatalog::load(
                root.join("backend_v2/data/inventory.json"),
                root.join("data/crafting.json"),
                root.join("data/equipment.json"),
            )
            .unwrap(),
        )
    }

    #[test]
    fn monster_builds_match_java_examples() {
        let (monsters, items) = catalogs();
        let herald = Mob::new(3, "pyre_herald", &monsters, &items).unwrap();
        assert_eq!(herald.unit.hp, 155);
        assert_eq!(herald.delay, 135);
        assert_eq!(herald.skill, "firebolt_t4");
        let slagback = Mob::new(2, "slagback", &monsters, &items).unwrap();
        assert_eq!(slagback.unit.hp, 175);
        assert_eq!(slagback.delay, 65);
        assert!(!slagback.skill.is_empty());
        let cindermaw = Mob::new(1, "cindermaw", &monsters, &items).unwrap();
        // Its own 260 and the health of its armor.
        assert!(cindermaw.unit.hp > 260);
        assert_eq!(cindermaw.basic, "rattle_t5");
        assert_eq!(cindermaw.skill, "bonk_t5");
        for species in ["golem1", "golem2", "golem3"] {
            let boss = Mob::new(1, species, &monsters, &items).unwrap();
            assert!(boss.unit.hp > 180);
            assert_eq!(boss.basic, "rattle_t5");
            assert_eq!(boss.skill, "bonk_t5");
        }
    }

    #[test]
    fn restore_rejects_malformed_combat_json() {
        let (_, items) = catalogs();
        let inventory = crate::game::models::inventory::Inventory::new(
            1,
            crate::game::models::inventory::Bag::default(),
        );
        let mut hero = Hero::new(1, &inventory, &items);
        assert!(hero.restore(None, 0).is_ok());
        assert!(hero.restore(Some("{"), 0).is_err());
        assert!(hero.restore(Some("null"), 0).is_err());
        assert!(hero.restore(Some("{}"), 0).is_err());
        assert!(hero.restore(Some(r#"{"cooldown":{},"hp":100}"#), 0).is_ok());
    }

    #[test]
    fn key_helpers_match_java() {
        assert_eq!(base_key("auto_attack_trident"), "auto_attack_trident");
        assert_eq!(base_key("rattle_t5"), "rattle");
        assert_eq!(base_key("needle_dive_t1"), "needle_dive");
        assert_eq!(key_tier("melee_auto_attack"), 1);
        assert_eq!(key_tier("firebolt_t4"), 4);
        assert!(per_source("curse_dot"));
        assert!(!per_source("guard_cut_buff"));
        assert_eq!(period("curse_dot"), 300);
        assert_eq!(period("ramp_run"), 50);
        assert_eq!(period("bleed"), 100);
    }
}
