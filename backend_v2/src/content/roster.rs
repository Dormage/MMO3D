//! Which map and tier each monster belongs to, what it wears, and its health.
//!
//! `backend_v2/data/monster_roster.json` is edited from the dashboard. A
//! monster's strength is computed from the same equipment rows players use;
//! health is a separate number and the only other balance knob.
//!
//! Bosses and animals also have a natural attack from `monster_items.json`.
//! It stays their basic attack whatever they wear, and its power follows the
//! tier of the equipped weapon.

use std::fs;
use std::path::{Path, PathBuf};

use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::content::ContentError;
use crate::content::combat::{AbilityDef, MonsterDef, tier_of};
use crate::content::items::ItemCatalog;
use crate::content::monsters::{MonsterBuild, MonsterCatalog, MonsterItem};

pub const FILE: &str = "monster_roster.json";
pub const MAX_HEALTH: i32 = 10_000_000;

/// The same equipment slots a player has.
pub const GEAR_SLOTS: [&str; 9] = [
    "main_hand",
    "off_hand",
    "helmet",
    "neck",
    "chest",
    "legs",
    "boots",
    "ring",
    "ring2",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MapRow {
    pub name: String,
    pub tier: i32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Rank {
    Normal,
    Boss,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RosterRow {
    /// The one map this monster is meant for. Placement is still free.
    pub map: String,
    /// Gear tier the monster is expected to wear.
    pub tier: i32,
    pub rank: Rank,
    /// Exact maximum health. Armour never changes it.
    pub health: i32,
    /// Slot to gear key, such as `"main_hand": "mace_t3"`.
    #[serde(default)]
    pub gear: IndexMap<String, String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct RosterFile {
    maps: IndexMap<String, MapRow>,
    monsters: IndexMap<String, RosterRow>,
}

#[derive(Debug, Clone, Default)]
pub struct Roster {
    maps: IndexMap<String, MapRow>,
    monsters: IndexMap<String, RosterRow>,
    path: PathBuf,
    /// File text at the last read or write, to notice outside edits.
    text: String,
    revision: u64,
}

impl Roster {
    pub fn load(path: PathBuf) -> Result<Self, ContentError> {
        let text = fs::read_to_string(&path)?;
        let file: RosterFile = serde_json::from_str(&text)
            .map_err(|error| ContentError::Json(format!("monster roster {path:?}: {error}")))?;
        Ok(Self {
            maps: file.maps,
            monsters: file.monsters,
            path,
            text,
            revision: 1,
        })
    }

    pub fn maps(&self) -> &IndexMap<String, MapRow> {
        &self.maps
    }

    pub fn monsters(&self) -> &IndexMap<String, RosterRow> {
        &self.monsters
    }

    pub fn row(&self, species: &str) -> Option<&RosterRow> {
        self.monsters.get(species)
    }

    pub fn revision(&self) -> u64 {
        self.revision
    }

    /// Check the parts of a row that do not depend on combat content.
    pub fn check(&self, row: &RosterRow) -> Result<(), String> {
        if !self.maps.contains_key(&row.map) {
            return Err("Choose one of the listed maps.".to_string());
        }
        if !(1..=6).contains(&row.tier) {
            return Err("Tier must be 1 to 6.".to_string());
        }
        if !(1..=MAX_HEALTH).contains(&row.health) {
            return Err(format!("Health must be 1 to {MAX_HEALTH}."));
        }
        Ok(())
    }

    /// Return a copy with one row replaced and written to disk.
    pub fn with_saved(&self, species: &str, row: RosterRow) -> Result<Self, ContentError> {
        if fs::read_to_string(&self.path)? != self.text {
            return ContentError::invalid(
                "The monster file was changed outside the dashboard. Restart the server first.",
            );
        }
        let mut next = self.clone();
        next.monsters.insert(species.to_string(), row);
        next.revision += 1;
        next.text = serde_json::to_string_pretty(&RosterFile {
            maps: next.maps.clone(),
            monsters: next.monsters.clone(),
        })? + "\n";
        let temp = self.path.with_extension("json.tmp");
        fs::write(&temp, &next.text)?;
        if let Err(error) = fs::rename(&temp, &self.path) {
            let _ = fs::remove_file(&temp);
            return Err(error.into());
        }
        Ok(next)
    }
}

pub fn default_path(content_dir: &Path) -> PathBuf {
    content_dir.join(FILE)
}

/// Weapon strength by tier, taken from the player's basic attack rows, which
/// all grow by five power per tier from fifteen.
fn weapon_scale(tier: i32) -> i32 {
    10 + 5 * tier.max(1)
}

/// The slot type an equipment slot accepts. Both ring slots take rings.
pub fn slot_kind(slot: &str) -> &str {
    if slot == "ring2" { "ring" } else { slot }
}

/// The natural attack of a monster: its private item, if it has one.
pub fn natural<'a>(
    monsters: &'a MonsterCatalog,
    species: &str,
) -> Option<(&'a str, &'a MonsterItem)> {
    monsters
        .build(species)?
        .build
        .items
        .iter()
        .find_map(|name| Some((name.as_str(), monsters.private_item(name)?)))
}

/// Player gear listed in the original build, by equipment slot.
pub fn build_gear(build: &MonsterBuild, items: &ItemCatalog) -> IndexMap<String, String> {
    let mut gear = IndexMap::new();
    for name in &build.build.items {
        let Some(slot) = name
            .rsplit_once("_t")
            .and_then(|(base, _)| items.gear_slot(base))
        else {
            continue;
        };
        let slot = if slot == "ring" && gear.contains_key("ring") {
            "ring2".to_string()
        } else {
            slot
        };
        gear.insert(slot, name.clone());
    }
    gear
}

/// Fighting time before a boss grows stronger, and how fast it does.
///
/// Without a limit, one careful player who never gets hit can wear down any
/// amount of health. The limit makes a boss's health decide how many players
/// are needed.
const FURY_AFTER_MS: i32 = 90_000;
const FURY_PERCENT: i32 = 5;

/// Give a boss the rule regular monsters lack. The dragon raid has its own.
pub fn add_boss_rules(def: &mut MonsterDef, row: &RosterRow) {
    if row.rank == Rank::Boss && !crate::game::combat::raid::DragonRaid::handles(&def.id) {
        def.fury_after_ms = FURY_AFTER_MS;
        def.fury_percent = FURY_PERCENT;
    }
}

/// Compute one monster's combat row from its base row, health and gear.
pub fn derive(
    base: &MonsterDef,
    health: i32,
    gear: &IndexMap<String, String>,
    monsters: &MonsterCatalog,
    items: &ItemCatalog,
    abilities: &IndexMap<String, AbilityDef>,
) -> Result<MonsterDef, String> {
    let species = base.id.as_str();
    let build = monsters
        .build(species)
        .ok_or_else(|| format!("{species} has no combat build."))?;
    let natural = natural(monsters, species);
    let mut stats: IndexMap<String, i32> = IndexMap::new();
    let mut basic = String::new();
    let mut skills = Vec::new();
    let mut weapon = None;

    if let Some(slot) = gear
        .keys()
        .find(|slot| !GEAR_SLOTS.contains(&slot.as_str()))
    {
        return Err(format!("Unknown equipment slot: {slot}."));
    }
    for slot in GEAR_SLOTS {
        let Some(name) = gear.get(slot) else {
            continue;
        };
        let unknown = || format!("Unknown item: {name}.");
        let (key, _) = name.rsplit_once("_t").ok_or_else(unknown)?;
        let tier = tier_of(name);
        let row = items.gear_tier(key, tier).ok_or_else(unknown)?;
        if items.gear_slot(key).as_deref() != Some(slot_kind(slot)) {
            return Err(format!("{} does not go in that slot.", row.name));
        }
        if row.stats.contains_key("resource_type") {
            return Err(format!("{} is a gathering tool.", row.name));
        }
        for (stat, value) in &row.stats {
            let value = value.as_i64().unwrap_or(0) as i32;
            *stats.entry(stat.clone()).or_insert(0) += value;
        }
        if slot == "main_hand" {
            weapon = Some((key.to_string(), tier));
            if natural.is_none() {
                basic = row.attack.clone().unwrap_or_default();
            }
        }
        // Armour skills only make sense for a player pressing a button.
        // Weapon and shield skills that need a target work for monsters.
        if matches!(slot, "main_hand" | "off_hand")
            && let Some(skill) = row.skill
            && let Some(ability) = abilities.get(&skill)
            && ability.trigger_range > 0
        {
            skills.push(skill);
        }
    }

    let mut def = base.clone();
    if let Some((name, item)) = natural {
        let own = tier_of(name);
        let tier = weapon.as_ref().map_or(own, |(_, tier)| *tier);
        let scale = |value: i32| value * weapon_scale(tier) / weapon_scale(own);
        for (stat, value) in &item.stats {
            let value = value.as_i64().unwrap_or(0) as i32;
            let value = if stat == "defense" {
                scale(value)
            } else {
                value
            };
            *stats.entry(stat.clone()).or_insert(0) += value;
        }
        def.innate_power = scale(item.base_power.unwrap_or(0));
        def.nova_power = scale(item.nova_power.unwrap_or(0));
    } else {
        let Some((key, _)) = &weapon else {
            return Err("This monster needs a weapon.".to_string());
        };
        let row = abilities
            .get(&basic)
            .ok_or_else(|| "That weapon has no basic attack.".to_string())?;
        // A hand-set reach belongs to the original weapon type.
        let same_type = build.build.items.iter().any(|name| {
            name.rsplit_once("_t")
                .is_some_and(|(base, _)| base == key.as_str())
        });
        def.reach = build
            .reach
            .filter(|_| same_type)
            .unwrap_or(f64::from(row.trigger_range));
        def.windup_ms = build
            .windup_ms
            .unwrap_or(row.cast_time_ms + row.execution_time_ms);
    }

    let stat = |key: &str| stats.get(key).copied().unwrap_or(0);
    let percent = |value: i32, key: &str| value * (100 + stat(key)) / 100;
    def.health = health;
    def.attack = percent(10 + stat("attack_power"), "attack_power_percent");
    def.defense = percent(10 + stat("defense"), "defense_percent");
    def.skill_power = 10 + stat("skill_power");
    def.combat_speed = crate::game::models::combat::attack_speed(
        stat("combat_speed"),
        stat("combat_speed_percent"),
    ) - 100;
    def.cooldown_reduction = stat("cooldown_reduction_percent");
    def.move_bonus = stat("move_speed_percent");
    def.regen = stat("base_regen");
    def.basic = basic;
    def.skill = skills.first().cloned().unwrap_or_default();
    def.skills = skills;
    Ok(def)
}

/// Sum of the player stats on the worn gear, for the dashboard.
pub fn gear_stats(gear: &IndexMap<String, String>, items: &ItemCatalog) -> IndexMap<String, i64> {
    let mut total = IndexMap::new();
    for name in gear.values() {
        let Some((key, _)) = name.rsplit_once("_t") else {
            continue;
        };
        let Some(row) = items.gear_tier(key, tier_of(name)) else {
            continue;
        };
        for (stat, value) in &row.stats {
            if let Some(value) = Value::as_i64(value) {
                *total.entry(stat.clone()).or_insert(0) += value;
            }
        }
    }
    total
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::content::combat::CombatCatalog;
    use std::path::Path;

    fn content() -> (CombatCatalog, MonsterCatalog, ItemCatalog, Roster) {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        let data = root.join("../data");
        (
            CombatCatalog::load(&data).unwrap(),
            MonsterCatalog::load(&data, root.join("data")).unwrap(),
            ItemCatalog::load(
                root.join("data/inventory.json"),
                data.join("crafting.json"),
                data.join("equipment.json"),
            )
            .unwrap(),
            Roster::load(default_path(&root.join("data"))).unwrap(),
        )
    }

    #[test]
    fn the_shipped_roster_assigns_every_monster() {
        let (combat, monsters, items, roster) = content();
        for species in combat.monsters().keys() {
            let chest = crate::game::services::population::is_chest(species);
            assert_eq!(roster.row(species).is_some(), !chest, "{species}");
        }
        combat.with_roster(roster, &monsters, &items).unwrap();
    }

    #[test]
    fn original_gear_gives_the_original_attack() {
        let (combat, monsters, items, roster) = content();
        for species in roster.monsters().keys() {
            let base = combat.monster(species).unwrap();
            let gear = build_gear(monsters.build(species).unwrap(), &items);
            let def = derive(
                base,
                base.health,
                &gear,
                &monsters,
                &items,
                combat.abilities(),
            )
            .unwrap();
            assert_eq!(def.health, base.health, "{species}");
            assert_eq!(
                (def.nova_power, def.reach, def.windup_ms, def.basic_key()),
                (
                    base.nova_power,
                    base.reach,
                    base.windup_ms,
                    base.basic_key()
                ),
                "{species}"
            );
        }
    }

    #[test]
    fn every_weapon_and_shield_works_on_every_kind_of_monster() {
        let (combat, monsters, items, _) = content();
        for species in ["kharoz", "bee", "road_knife"] {
            let base = combat.monster(species).unwrap();
            let mut tried = 0;
            for (key, item) in items.equipment_snapshot() {
                if !matches!(item.slot.as_str(), "main_hand" | "off_hand") {
                    continue;
                }
                for tier in 1..=6 {
                    let grade = items.gear_tier(&key, tier).unwrap();
                    let mut gear = IndexMap::new();
                    gear.insert("main_hand".to_string(), format!("mace_t{tier}"));
                    gear.insert(item.slot.clone(), format!("{key}_t{tier}"));
                    let result = derive(base, 100, &gear, &monsters, &items, combat.abilities());
                    let tool = grade.stats.contains_key("resource_type");
                    assert_eq!(result.is_err(), tool, "{species} {key} {tier}");
                    tried += 1;
                }
            }
            assert!(tried > 60);
        }
    }

    #[test]
    fn bad_gear_is_refused() {
        let (combat, monsters, items, _) = content();
        let base = combat.monster("road_knife").unwrap();
        for (slot, item) in [
            ("helmet", "mace_t1"),
            ("cape", "mace_t1"),
            ("main_hand", "mace_t9"),
            ("main_hand", "nothing"),
        ] {
            let gear = IndexMap::from([(slot.to_string(), item.to_string())]);
            assert!(derive(base, 100, &gear, &monsters, &items, combat.abilities()).is_err());
        }
        // A humanoid without a natural attack cannot fight bare-handed.
        let bare = IndexMap::new();
        assert!(derive(base, 100, &bare, &monsters, &items, combat.abilities()).is_err());
    }
}
