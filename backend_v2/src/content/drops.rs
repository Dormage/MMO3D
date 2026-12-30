//! What monsters and treasure chests drop.
//!
//! `backend_v2/data/monster_drops.json` is edited from the dashboard. Every
//! row is rolled on its own, once per looting player or opened chest.

use std::fs;
use std::path::{Path, PathBuf};

use indexmap::IndexMap;
use rand::Rng;
use serde::{Deserialize, Serialize};

use crate::content::ContentError;
use crate::content::items::ItemCatalog;

pub const FILE: &str = "monster_drops.json";
/// Stands for a random ingredient that only monsters and chests drop.
pub const ANY_SPECIAL: &str = "any_special";
/// The best tier with such ingredients. Tier 6 gear takes a boss's shard.
pub const SPECIAL_TIERS: i32 = 5;
const MOST_ROWS: usize = 60;
const MOST_GOLD: i32 = 1_000_000;
const STACK: i32 = 99;

fn one() -> i32 {
    1
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DropRow {
    pub item: String,
    /// Only for ingredients that exist in several tiers. Without it they have
    /// the tier of the monster.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tier: Option<i32>,
    /// Percent.
    pub chance: f64,
    #[serde(default = "one")]
    pub min: i32,
    #[serde(default = "one")]
    pub max: i32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DropTable {
    pub gold: i32,
    /// Percent chance of a crafted piece from the Black Market. Chests only.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub gear: Option<f64>,
    pub items: Vec<DropRow>,
}

impl DropTable {
    /// For a monster nobody set up yet.
    fn standard() -> Self {
        let row = |item: &str, chance| DropRow {
            item: item.to_string(),
            tier: None,
            chance,
            min: 1,
            max: 1,
        };
        Self {
            gold: 5,
            gear: None,
            items: vec![row("knowledge_essence", 100.0), row(ANY_SPECIAL, 0.5)],
        }
    }

    pub fn check(&self, chest: bool, items: &ItemCatalog) -> Result<(), String> {
        let percent = |value: f64| (0.0..=100.0).contains(&value);
        if !(0..=MOST_GOLD).contains(&self.gold) {
            return Err(format!("Gold must be 0 to {MOST_GOLD}."));
        }
        if self.gear.is_some() != chest {
            return Err("Only chests hold crafted gear.".to_string());
        }
        if self.gear.is_some_and(|chance| !percent(chance)) {
            return Err("A chance must be 0 to 100 percent.".to_string());
        }
        if self.items.len() > MOST_ROWS {
            return Err(format!("Use at most {MOST_ROWS} drops."));
        }
        for row in &self.items {
            let special = row.item == ANY_SPECIAL || items.is_special(&row.item);
            let stacks = items.materials().contains_key(&row.item);
            if !(special || stacks) || items.rules(&row.item).contraband {
                return Err(format!("{} cannot be a drop.", row.item));
            }
            if !percent(row.chance) {
                return Err("A chance must be 0 to 100 percent.".to_string());
            }
            if row.min < 1 || row.max < row.min || row.max > STACK {
                return Err(format!("An amount must be 1 to {STACK}, lowest first."));
            }
            if row
                .tier
                .is_some_and(|tier| !special || !(1..=SPECIAL_TIERS).contains(&tier))
            {
                return Err(format!(
                    "Only special ingredients have a tier, 1 to {SPECIAL_TIERS}."
                ));
            }
        }
        Ok(())
    }

    /// Item, tier and count of everything that drops this time.
    pub fn roll(
        &self,
        monster_tier: i32,
        items: &ItemCatalog,
        random: &mut impl Rng,
    ) -> Vec<(String, i32, i32)> {
        let mut found = Vec::new();
        for row in &self.items {
            if random.random_range(0.0..100.0) >= row.chance {
                continue;
            }
            let key = if row.item == ANY_SPECIAL {
                let index = random.random_range(0..items.specials().len());
                items.specials()[index].clone()
            } else {
                row.item.clone()
            };
            let tier = if items.is_special(&key) {
                row.tier.unwrap_or(monster_tier).clamp(1, SPECIAL_TIERS)
            } else {
                items.grade(&key)
            };
            found.push((key, tier, random.random_range(row.min..=row.max)));
        }
        found
    }
}

#[derive(Debug, Clone)]
pub struct Drops {
    tables: IndexMap<String, DropTable>,
    path: PathBuf,
    /// File text at the last read or write, to notice outside edits.
    text: String,
    revision: u64,
}

impl Drops {
    pub fn load(content_dir: &Path) -> Result<Self, ContentError> {
        let path = content_dir.join(FILE);
        let text = fs::read_to_string(&path)?;
        let tables = serde_json::from_str(&text)
            .map_err(|error| ContentError::Json(format!("monster drops {path:?}: {error}")))?;
        Ok(Self {
            tables,
            path,
            text,
            revision: 1,
        })
    }

    pub fn table(&self, species: &str) -> DropTable {
        self.tables
            .get(species)
            .cloned()
            .unwrap_or_else(DropTable::standard)
    }

    pub fn tables(&self) -> &IndexMap<String, DropTable> {
        &self.tables
    }

    pub fn revision(&self) -> u64 {
        self.revision
    }

    /// Return a copy with one table replaced and written to disk.
    pub fn with_saved(&self, species: &str, table: DropTable) -> Result<Self, ContentError> {
        if fs::read_to_string(&self.path)? != self.text {
            return ContentError::invalid(
                "The drops file was changed outside the dashboard. Restart the server first.",
            );
        }
        let mut next = self.clone();
        next.tables.insert(species.to_string(), table);
        next.revision += 1;
        next.text = serde_json::to_string_pretty(&next.tables)? + "\n";
        let temp = self.path.with_extension("json.tmp");
        fs::write(&temp, &next.text)?;
        if let Err(error) = fs::rename(&temp, &self.path) {
            let _ = fs::remove_file(&temp);
            return Err(error.into());
        }
        Ok(next)
    }

    /// The same drops, saved somewhere else.
    #[cfg(test)]
    pub fn moved(&self, path: PathBuf) -> Self {
        fs::write(&path, &self.text).unwrap();
        Self {
            path,
            ..self.clone()
        }
    }

    #[cfg(test)]
    pub fn set(&mut self, species: &str, table: DropTable) {
        self.tables.insert(species.to_string(), table);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::content::items::OfferGroup;
    use crate::content::roster::{Rank, Roster, default_path};

    fn content() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("data")
    }

    fn items() -> ItemCatalog {
        let data = content().join("../../data");
        ItemCatalog::load(
            content().join("inventory.json"),
            data.join("crafting.json"),
            data.join("equipment.json"),
        )
        .unwrap()
    }

    fn row(item: &str, chance: f64) -> DropRow {
        DropRow {
            item: item.to_string(),
            tier: None,
            chance,
            min: 1,
            max: 1,
        }
    }

    #[test]
    fn every_ingredient_drops_in_every_tier() {
        let (items, drops) = (items(), Drops::load(&content()).unwrap());
        let roster = Roster::load(default_path(&content())).unwrap();
        for (species, table) in drops.tables() {
            let chest = species.starts_with("chest_t");
            table.check(chest, &items).unwrap();
            assert!(chest || roster.row(species).is_some(), "{species}");
        }
        assert_eq!(drops.tables().len(), roster.monsters().len() + 6);
        for tier in 1..=SPECIAL_TIERS {
            for key in items.specials() {
                let found = roster.monsters().iter().any(|(species, info)| {
                    let table = drops.table(species);
                    let mut rows = table.items.iter();
                    rows.any(|row| row.item == *key && row.tier.unwrap_or(info.tier) == tier)
                });
                assert!(found, "nothing drops a tier {tier} {key}");
            }
        }
        // Ingredients stay rare. A flood of them would flood the market with gear.
        for (species, info) in roster.monsters() {
            let table = drops.table(species);
            let special = table.items.iter().filter(|row| items.is_special(&row.item));
            let total: f64 = special.map(|row| row.chance).sum();
            assert!(total <= 1.2, "{species} gives {total} percent");
            assert!(species != "bear_cub" || total == 0.0);
            assert!(info.tier <= SPECIAL_TIERS || info.rank == Rank::Boss || total < 0.2);
        }
    }

    #[test]
    fn all_gear_but_tools_needs_something_from_a_monster() {
        let items = items();
        for (name, recipe) in items.offers(OfferGroup::Recipes) {
            let cost = recipe.cost.as_ref().unwrap();
            let special: Vec<_> = cost.keys().filter(|key| items.is_special(key)).collect();
            let shard = cost.contains_key("primordial_shard");
            if ["pickaxe", "woodcutting_axe"].contains(&recipe.key.as_str()) {
                assert!(special.is_empty() && !shard, "{name}");
            } else {
                assert_eq!(
                    (special.len(), shard),
                    (usize::from(recipe.tier < 6), recipe.tier == 6)
                );
                assert!(
                    special
                        .iter()
                        .all(|key| items.made_with(key).contains(&recipe.key))
                );
            }
        }
    }

    #[test]
    fn rolls_have_the_tier_of_the_monster() {
        let items = items();
        let mut random = rand::rng();
        let table = |rows: Vec<DropRow>| DropTable {
            gold: 0,
            gear: None,
            items: rows,
        };
        let sure = table(vec![
            row("razor_fang", 100.0),
            row("treated_wood", 100.0),
            DropRow {
                tier: Some(2),
                min: 3,
                max: 3,
                ..row("razor_fang", 100.0)
            },
            row("ore", 0.0),
        ]);
        let found = sure.roll(4, &items, &mut random);
        let fang = |tier, count| ("razor_fang".to_string(), tier, count);
        assert_eq!(
            found,
            [fang(4, 1), ("treated_wood".to_string(), 3, 1), fang(2, 3)]
        );
        // Nothing special has tier 6.
        assert_eq!(sure.roll(6, &items, &mut random)[0].1, 5);
        let any = table(vec![row(ANY_SPECIAL, 25.0)]);
        let hits = (0..4000).flat_map(|_| any.roll(1, &items, &mut random));
        let hits: Vec<_> = hits.collect();
        assert!((800..1200).contains(&hits.len()), "{}", hits.len());
        assert!(
            hits.iter()
                .all(|(key, tier, _)| items.is_special(key) && *tier == 1)
        );
    }

    #[test]
    fn wrong_tables_are_refused() {
        let items = items();
        let check = |change: fn(&mut DropTable), chest| {
            let mut table = DropTable::standard();
            change(&mut table);
            table.check(chest, &items).is_ok()
        };
        assert!(check(|_| {}, false));
        assert!(!check(|_| {}, true));
        assert!(!check(|table| table.gear = Some(5.0), false));
        assert!(check(|table| table.gear = Some(5.0), true));
        assert!(!check(|table| table.gold = -1, false));
        assert!(!check(|table| table.items[0].chance = 100.5, false));
        assert!(!check(|table| table.items[0].chance = f64::NAN, false));
        assert!(!check(|table| table.items[0].tier = Some(1), false));
        assert!(check(|table| table.items[1].tier = Some(1), false));
        assert!(!check(|table| table.items[1].tier = Some(6), false));
        assert!(!check(|table| table.items[1].max = 0, false));
        assert!(!check(
            |table| table.items[0].item = "mace".to_string(),
            false
        ));
        assert!(!check(
            |table| table.items[0].item = "green_spice".to_string(),
            false
        ));
    }
}
