//! Item, crafting, shop, and refining catalogs.
//!
//! `backend_v2/data/inventory.json` holds the static goods. The crafting
//! recipe file is inserted under `RECIPES` at load time, the same shape Java
//! builds in its static initializer. Equipment stays editable from the
//! dashboard.

use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;

use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

pub const BAG: usize = 35;
pub const BANK: usize = 45;
const RULES_FILE: &str = "item_rules.json";
pub const ONE_HAND: [&str; 15] = [
    "arming_sword",
    "katana",
    "longsword",
    "scimitar",
    "flail",
    "mace",
    "waraxe",
    "trident",
    "scythe",
    "long_spear",
    "curse_staff",
    "loop_staff",
    "s_staff",
    "great_bow",
    "recurve_bow",
];

use crate::content::ContentError;
use crate::content::combat::CombatCatalog;

fn invalid<T>(message: impl Into<String>) -> Result<T, ContentError> {
    ContentError::invalid(message)
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GearTier {
    pub id: i32,
    pub name: String,
    #[serde(default)]
    pub stats: Map<String, Value>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub attack: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub skill: Option<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub passives: Vec<String>,
}

impl GearTier {
    pub fn stat(&self, key: &str) -> Option<i64> {
        self.stats.get(key).and_then(Value::as_i64)
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GearItem {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub icon: Option<String>,
    pub slot: String,
    pub tiers: IndexMap<String, GearTier>,
}

#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct Offer {
    pub key: String,
    pub tier: i32,
    #[serde(default)]
    pub price: Option<i32>,
    #[serde(default)]
    pub cost: Option<IndexMap<String, i32>>,
    #[serde(default)]
    pub group: Option<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OfferGroup {
    Stock,
    /// The blacksmith's tools.
    SmithStock,
    Refine,
    Recipes,
}

#[derive(Debug, Clone, Deserialize)]
pub struct RefineStation {
    pub gold: i64,
    pub input: String,
    pub first: i32,
    pub name: String,
    pub action: String,
    pub result: String,
    pub outputs: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct RefinementRules {
    pub duration_ms: i64,
    pub amounts: Vec<i32>,
    pub chances: Vec<Vec<f64>>,
}

#[derive(Debug, Clone, Deserialize)]
struct GoodsData {
    #[serde(rename = "STOCK")]
    stock: IndexMap<String, Offer>,
    #[serde(rename = "SMITH_STOCK")]
    smith_stock: IndexMap<String, Offer>,
    #[serde(rename = "REFINE")]
    refine: IndexMap<String, Offer>,
    #[serde(rename = "RECIPES")]
    recipes: IndexMap<String, Offer>,
    #[serde(rename = "SAWMILL")]
    sawmill: RefineStation,
    #[serde(rename = "FURNACE")]
    furnace: RefineStation,
    #[serde(rename = "ESSENCE")]
    essence: RefineStation,
    #[serde(rename = "REFINING")]
    refining: RefinementRules,
    #[serde(rename = "CRAFTING")]
    crafting: CraftingRules,
    /// What only monsters and chests drop, and the gear made with it.
    #[serde(rename = "SPECIAL")]
    special: IndexMap<String, Vec<String>>,
    #[serde(rename = "SMUGGLING")]
    smuggling: Smuggling,
    materials: IndexMap<String, i32>,
}

/// Goods that only two NPCs in different cities deal in.
#[derive(Debug, Clone, Deserialize)]
pub struct Smuggling {
    /// How many fit into one bag slot.
    pub stack: i32,
    /// What one costs, and what the other NPC pays for it.
    pub price: i64,
    pub reward: i64,
    /// By the key of the NPC.
    npcs: IndexMap<String, Smuggler>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct Smuggler {
    pub sells: String,
    pub buys: String,
}

#[derive(Debug, Clone, Deserialize)]
struct CraftingRules {
    /// Seconds of work at the bench, by tier.
    seconds: Vec<i64>,
}

/// What must not happen to an item, whatever its tier. Set per item in
/// `data/item_rules.json` or from the dashboard; items without a row are free.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct ItemRules {
    /// Kept on death, never looted by a killer, and cannot be dropped.
    pub no_destroy: bool,
    /// Never changes hands: no trades, guild bank, auctions, or loot on death.
    pub no_trade: bool,
    /// No shop, Black Market, or auction sale.
    pub no_sell: bool,
    /// A player who kills the carrier gets all of it. After any other death it
    /// stays on the ground there. No bank and no teleporter takes it.
    pub contraband: bool,
}

/// Shared item catalog. Goods are immutable after load. Equipment can be
/// replaced one tier at a time by the dashboard, matching Java's static GEAR.
pub struct ItemCatalog {
    data: GoodsData,
    specials: Vec<String>,
    equipment: Mutex<IndexMap<String, GearItem>>,
    equipment_file: PathBuf,
    /// The rules and a revision that grows with every edit.
    rules: Mutex<(IndexMap<String, ItemRules>, u64)>,
}

impl ItemCatalog {
    pub fn load(
        inventory_file: impl Into<PathBuf>,
        crafting_file: impl Into<PathBuf>,
        equipment_file: impl Into<PathBuf>,
    ) -> Result<Self, ContentError> {
        let inventory_file = inventory_file.into();
        let crafting_file = crafting_file.into();
        let equipment_file = equipment_file.into();

        let goods: Value = serde_json::from_str(&fs::read_to_string(&inventory_file)?)?;
        let mut goods = goods.as_object().cloned().ok_or_else(|| {
            ContentError::Json("Inventory catalog root must be an object.".to_string())
        })?;
        let recipes: Value = serde_json::from_str(&fs::read_to_string(&crafting_file)?)?;
        let recipes = recipes.as_object().cloned().ok_or_else(|| {
            ContentError::Json("Crafting catalog root must be an object.".to_string())
        })?;
        goods.insert("RECIPES".to_string(), Value::Object(recipes));
        let data: GoodsData = serde_json::from_value(Value::Object(goods))?;

        let equipment: IndexMap<String, GearItem> =
            serde_json::from_str(&fs::read_to_string(&equipment_file)?)?;
        let rules = serde_json::from_str(&fs::read_to_string(
            equipment_file.with_file_name(RULES_FILE),
        )?)?;
        Ok(Self {
            specials: data.special.keys().cloned().collect(),
            data,
            equipment: Mutex::new(equipment),
            equipment_file,
            rules: Mutex::new((rules, 1)),
        })
    }

    pub fn rules(&self, key: &str) -> ItemRules {
        let rules = self.rules.lock().unwrap();
        rules.0.get(key).copied().unwrap_or_default()
    }

    pub fn all_rules(&self) -> IndexMap<String, ItemRules> {
        self.rules.lock().unwrap().0.clone()
    }

    pub fn rules_revision(&self) -> u64 {
        self.rules.lock().unwrap().1
    }

    /// Change rules without touching the shipped file.
    #[cfg(test)]
    pub fn set_test_rules(&self, key: &str, rules: ItemRules) {
        let mut current = self.rules.lock().unwrap();
        current.0.insert(key.to_string(), rules);
        current.1 += 1;
    }

    /// Save one item's rules to disk, then use them.
    pub fn edit_rules(&self, key: &str, rules: ItemRules) -> Result<(), ContentError> {
        if self.slot_for_key(key).is_err() && !self.data.materials.contains_key(key) {
            return invalid("Choose a valid item.");
        }
        let mut current = self.rules.lock().unwrap();
        let mut next = current.0.clone();
        next.insert(key.to_string(), rules);
        let file = self.equipment_file.with_file_name(RULES_FILE);
        let temp = file.with_extension("json.tmp");
        fs::write(&temp, format!("{}\n", serde_json::to_string_pretty(&next)?))?;
        fs::rename(&temp, &file)?;
        *current = (next, current.1 + 1);
        Ok(())
    }

    /// Milliseconds of work a piece of this tier takes at the bench.
    pub fn craft_ms(&self, tier: i32) -> i64 {
        let seconds = &self.data.crafting.seconds;
        let index = usize::try_from(tier - 1).unwrap_or(0);
        1000 * seconds.get(index).or(seconds.last()).copied().unwrap_or(0)
    }

    pub fn materials(&self) -> &IndexMap<String, i32> {
        &self.data.materials
    }

    /// Ingredients that only monsters and chests drop. They have tiers.
    pub fn specials(&self) -> &[String] {
        &self.specials
    }

    pub fn is_special(&self, key: &str) -> bool {
        self.data.special.contains_key(key)
    }

    /// The gear a special ingredient is for.
    pub fn made_with(&self, key: &str) -> &[String] {
        self.data.special.get(key).map_or(&[], Vec::as_slice)
    }

    /// The one tier an ordinary material has.
    pub fn grade(&self, key: &str) -> i32 {
        let stations = [&self.data.sawmill, &self.data.furnace, &self.data.essence];
        stations
            .iter()
            .find_map(|station| station.outputs.iter().position(|output| output == key))
            .map_or_else(|| ingredient_tier(key, 1), |index| index as i32 + 1)
    }

    pub fn offers(&self, group: OfferGroup) -> &IndexMap<String, Offer> {
        match group {
            OfferGroup::Stock => &self.data.stock,
            OfferGroup::SmithStock => &self.data.smith_stock,
            OfferGroup::Refine => &self.data.refine,
            OfferGroup::Recipes => &self.data.recipes,
        }
    }

    pub fn smuggling(&self) -> &Smuggling {
        &self.data.smuggling
    }

    pub fn smuggler(&self, npc: &str) -> Option<&Smuggler> {
        self.data.smuggling.npcs.get(npc)
    }

    pub fn sold_in_shops(&self, key: &str, tier: i32) -> bool {
        [OfferGroup::Stock, OfferGroup::SmithStock]
            .into_iter()
            .flat_map(|group| self.offers(group).values())
            .any(|offer| offer.key == key && offer.tier == tier)
    }

    pub fn offer(&self, group: OfferGroup, name: &str) -> Option<&Offer> {
        self.offers(group).get(name)
    }

    pub fn station(&self, action: &str) -> Option<&RefineStation> {
        match action {
            "mill_wood" => Some(&self.data.sawmill),
            "smelt_ore" => Some(&self.data.furnace),
            "refine_essence" => Some(&self.data.essence),
            _ => None,
        }
    }

    pub fn refinement(&self) -> &RefinementRules {
        &self.data.refining
    }

    pub fn limit(&self, key: &str) -> i32 {
        if self
            .data
            .smuggling
            .npcs
            .values()
            .any(|npc| npc.sells == key)
        {
            self.data.smuggling.stack
        } else if self.data.materials.contains_key(key) {
            99
        } else {
            1
        }
    }

    pub fn definition(&self, key: &str, tier: i32) -> Result<i32, String> {
        if !(1..=6).contains(&tier) {
            return Err("Invalid tier.".to_string());
        }
        if let Some(id) = self.data.materials.get(key) {
            return Ok(*id);
        }
        if key == "cape" {
            return Ok(-200 - tier);
        }
        let equipment = self.equipment.lock().unwrap();
        equipment
            .get(key)
            .and_then(|item| item.tiers.get(&tier.to_string()))
            .map(|tier| tier.id)
            .ok_or_else(|| "Unknown item.".to_string())
    }

    pub fn slot_for_key(&self, key: &str) -> Result<String, String> {
        match key {
            "cape" => Ok("back".to_string()),
            _ if self.data.materials.contains_key(key) => Ok(String::new()),
            _ => {
                let equipment = self.equipment.lock().unwrap();
                equipment
                    .get(key)
                    .map(|item| item.slot.clone())
                    .ok_or_else(|| "Unknown item.".to_string())
            }
        }
    }

    pub fn quest_item_keys(&self) -> BTreeSet<String> {
        let mut keys = BTreeSet::new();
        {
            let equipment = self.equipment.lock().unwrap();
            keys.extend(
                equipment
                    .keys()
                    .filter(|key| !key.starts_with("relic_"))
                    .cloned(),
            );
        }
        keys.extend(self.data.materials.keys().cloned());
        keys.insert("cape".to_string());
        keys
    }

    pub fn equipment_snapshot(&self) -> IndexMap<String, GearItem> {
        self.equipment.lock().unwrap().clone()
    }

    pub fn gear_item(&self, key: &str) -> Option<GearItem> {
        self.equipment.lock().unwrap().get(key).cloned()
    }

    pub fn gear_slot(&self, key: &str) -> Option<String> {
        self.equipment
            .lock()
            .unwrap()
            .get(key)
            .map(|item| item.slot.clone())
    }

    pub fn gear_tier(&self, key: &str, tier: i32) -> Option<GearTier> {
        self.equipment
            .lock()
            .unwrap()
            .get(key)
            .and_then(|item| item.tiers.get(&tier.to_string()))
            .cloned()
    }

    /// Replace everything about one tier except its id. The disk file is reread
    /// before the write so unrelated external edits survive.
    pub fn edit_gear_tier(
        &self,
        key: &str,
        tier: i32,
        draft: GearDraft,
        combat: &CombatCatalog,
    ) -> Result<(), ContentError> {
        if key.starts_with("relic_") {
            return invalid("Boss relics are cosmetic and cannot be edited.");
        }
        let mut equipment = self.equipment.lock().unwrap();
        let Some(item) = equipment.get_mut(key) else {
            return invalid("Choose a valid item and tier.");
        };
        let slot = item.slot.clone();
        let Some(current) = item.tiers.get_mut(&tier.to_string()) else {
            return invalid("That item tier does not exist.");
        };
        let next = draft.check(key, &slot, current, combat)?;

        let mut disk: IndexMap<String, GearItem> =
            serde_json::from_str(&fs::read_to_string(&self.equipment_file)?)?;
        let disk_tier = disk
            .get_mut(key)
            .and_then(|item| item.tiers.get_mut(&tier.to_string()))
            .ok_or_else(|| ContentError::Invalid("That item tier does not exist.".to_string()))?;
        *disk_tier = next.clone();
        let temp = self.equipment_file.with_extension("json.tmp");
        fs::write(&temp, format!("{}\n", serde_json::to_string_pretty(&disk)?))?;
        fs::rename(&temp, &self.equipment_file)?;
        *current = next;
        Ok(())
    }
}

/// Every stat that gear can give a player. Anything else would do nothing.
pub const GEAR_STATS: [&str; 12] = [
    "attack_power",
    "attack_power_percent",
    "skill_power",
    "defense",
    "defense_percent",
    "max_hp",
    "base_regen",
    "combat_speed",
    "combat_speed_percent",
    "cooldown_reduction_percent",
    "move_speed_percent",
    "lifesteal",
];
/// What a tool has besides.
const TOOL_STATS: [&str; 2] = ["gather_power", "gather_speed_ms"];

/// One item tier as written in the dashboard.
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GearDraft {
    /// Only for reading. It must stay as it is.
    #[serde(default)]
    pub id: Option<i32>,
    pub name: String,
    #[serde(default)]
    pub stats: Map<String, Value>,
    #[serde(default)]
    pub attack: Option<String>,
    #[serde(default)]
    pub skill: Option<String>,
    #[serde(default)]
    pub passives: Vec<String>,
}

impl GearDraft {
    fn check(
        self,
        key: &str,
        slot: &str,
        current: &GearTier,
        combat: &CombatCatalog,
    ) -> Result<GearTier, ContentError> {
        if self.id.is_some_and(|id| id != current.id) {
            return invalid(format!("The id must stay {}.", current.id));
        }
        let name = self.name.trim();
        if name.is_empty() || name.encode_utf16().count() > 100 {
            return invalid("The name needs 1 to 100 characters.");
        }
        let tool = current.stats.get("resource_type");
        if self.stats.get("resource_type") != tool {
            return invalid("The resource_type cannot be changed.");
        }
        let mut stats = Map::new();
        for (stat, value) in self.stats {
            if stat == "resource_type" {
                stats.insert(stat, value);
                continue;
            }
            let known = GEAR_STATS.contains(&stat.as_str())
                || tool.is_some() && TOOL_STATS.contains(&stat.as_str());
            if !known {
                return invalid(format!("Unknown item stat: {stat}"));
            }
            let number = value.as_f64().filter(|number| number.fract() == 0.0);
            let Some(number) = number else {
                return invalid(format!("{stat} must be a whole number."));
            };
            if !(-1000.0..=10_000.0).contains(&number) {
                return invalid(format!("{stat} must be from -1000 to 10000."));
            }
            stats.insert(stat, Value::from(number as i32));
        }
        if tool.is_some() {
            let stat = |key: &str| stats.get(key).and_then(Value::as_i64);
            if !matches!(stat("gather_speed_ms"), Some(400..=5000))
                || !matches!(stat("gather_power"), Some(1..=96))
            {
                return invalid("Tool swing must be 400–5000 ms and power 1–96.");
            }
        }
        if self.attack.is_some() && slot != "main_hand" {
            return invalid("Only a weapon can have an attack.");
        }
        if self.attack.is_none() && is_one_hand(key) {
            return invalid("A weapon needs an attack.");
        }
        for id in [&self.attack, &self.skill].into_iter().flatten() {
            if combat.ability(id).is_none() {
                return invalid(format!("Unknown ability: {id}"));
            }
        }
        for id in &self.passives {
            if !combat.effect(id).is_some_and(|effect| effect.carrier) {
                return invalid(format!("Unknown passive: {id}"));
            }
        }
        Ok(GearTier {
            id: current.id,
            name: name.to_string(),
            stats,
            attack: self.attack,
            skill: self.skill,
            passives: self.passives,
        })
    }
}

pub fn ingredient_tier(key: &str, tier: i32) -> i32 {
    match key {
        "prism_shard" => 4,
        "azure_scale" => 5,
        "solar_thread" | "primordial_shard" => 6,
        _ => tier,
    }
}

pub fn is_one_hand(key: &str) -> bool {
    ONE_HAND.contains(&key)
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::*;

    fn root() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
    }

    fn catalog() -> ItemCatalog {
        let root = root();
        ItemCatalog::load(
            root.join("backend_v2/data/inventory.json"),
            root.join("data/crafting.json"),
            root.join("data/equipment.json"),
        )
        .unwrap()
    }

    #[test]
    fn checked_in_catalogs_have_the_java_shapes() {
        let catalog = catalog();
        assert_eq!(catalog.materials().len(), 64);
        assert_eq!(catalog.offers(OfferGroup::Recipes).len(), 318);
        assert_eq!(catalog.offers(OfferGroup::Stock).len(), 18);
        // The blacksmith sells the two plain tools and nothing else.
        let tools = catalog.offers(OfferGroup::SmithStock).values();
        let tools: Vec<_> = tools.map(|it| (it.key.as_str(), it.tier)).collect();
        assert_eq!(tools, [("pickaxe", 1), ("woodcutting_axe", 1)]);
        assert_eq!(catalog.offers(OfferGroup::Refine).len(), 1);
        assert_eq!(catalog.limit("straight_guard"), 99);
        // What one smuggler sells, the other one buys, and nobody else does.
        let terms = catalog.smuggling();
        assert!(terms.reward > terms.price);
        for (npc, other) in [("tobin", "qadir"), ("qadir", "tobin")] {
            let goods = &catalog.smuggler(npc).unwrap().sells;
            assert_eq!(*goods, catalog.smuggler(other).unwrap().buys);
            assert_eq!(catalog.limit(goods), terms.stack);
            assert_eq!(catalog.slot_for_key(goods).unwrap(), "");
            let rules = catalog.rules(goods);
            assert!(rules.contraband && rules.no_sell && !rules.no_trade);
        }
        assert_eq!(catalog.limit("arming_sword"), 1);
        assert_eq!(catalog.definition("arming_sword", 1), Ok(11000));
        assert_eq!(catalog.definition("straight_guard", 1), Ok(2001));
        assert_eq!(catalog.definition("cape", 2), Ok(-202));
        assert!(catalog.definition("gloves", 3).is_err());
        assert_eq!(catalog.slot_for_key("arming_sword").unwrap(), "main_hand");
        assert_eq!(catalog.slot_for_key("cape").unwrap(), "back");
        assert!(catalog.slot_for_key("gloves").is_err());
        assert_eq!(catalog.slot_for_key("straight_guard").unwrap(), "");
        assert!(is_one_hand("katana"));
        assert!(is_one_hand("great_bow"));
        assert!(is_one_hand("recurve_bow"));
        assert!(!is_one_hand("round_shield"));
        assert_eq!(ingredient_tier("prism_shard", 1), 4);
        assert_eq!(ingredient_tier("azure_scale", 1), 5);
        assert_eq!(ingredient_tier("solar_thread", 1), 6);
        assert_eq!(ingredient_tier("primordial_shard", 1), 6);
        assert_eq!(ingredient_tier("wood_log", 3), 3);
        assert_eq!(catalog.quest_item_keys().len(), 117);
        assert!(!catalog.quest_item_keys().contains("gloves"));
        assert!(catalog.quest_item_keys().contains("arming_sword"));
        assert!(catalog.quest_item_keys().contains("straight_guard"));

        let recipe = catalog
            .offer(OfferGroup::Recipes, "arming_sword_t1")
            .unwrap();
        assert_eq!(recipe.key, "arming_sword");
        assert_eq!(recipe.tier, 1);
        assert_eq!(recipe.group.as_deref(), Some("Blades"));
        assert_eq!(
            recipe.cost.as_ref().unwrap().keys().collect::<Vec<_>>(),
            [
                "scavenged_wood",
                "slag_metal",
                "knowledge_dust",
                "straight_guard"
            ]
        );
        let station = catalog.station("mill_wood").unwrap();
        assert_eq!(station.first, 109);
        assert_eq!(station.outputs.len(), 6);
        assert_eq!(catalog.refinement().duration_ms, 2000);
        assert_eq!(catalog.refinement().chances.len(), 3);
        assert_eq!(catalog.gear_tier("arming_sword", 1).unwrap().id, 11000);
        let sunward = catalog.gear_tier("sunward_amulet", 1).unwrap();
        assert_eq!(sunward.passives, ["sunward_amulet_t1"]);
        assert!(sunward.skill.is_none());
        let ring = catalog.gear_tier("mossbound_ring", 1).unwrap();
        assert_eq!(ring.passives, ["mossbound_ring"]);
        let starling = catalog.gear_tier("starling_ring", 6).unwrap();
        assert_eq!(starling.passives, ["starling_ring"]);
        assert_eq!(
            catalog
                .gear_tier("arming_sword", 1)
                .unwrap()
                .stat("attack_power"),
            Some(15)
        );
        assert_eq!(
            catalog
                .equipment_snapshot()
                .keys()
                .next()
                .map(String::as_str),
            Some("arming_sword")
        );
    }

    #[test]
    fn wings_are_kept_and_unsold_and_rules_can_be_edited() {
        let shipped = catalog();
        for key in shipped.equipment_snapshot().keys() {
            let wings = key.starts_with("relic_");
            let expected = ItemRules {
                no_destroy: wings,
                no_sell: wings,
                ..ItemRules::default()
            };
            assert_eq!(shipped.rules(key), expected, "{key}");
        }

        let directory = tempfile::tempdir().unwrap();
        let equipment_file = directory.path().join("equipment.json");
        for name in ["equipment.json", RULES_FILE] {
            fs::copy(root().join("data").join(name), directory.path().join(name)).unwrap();
        }
        let load = || {
            ItemCatalog::load(
                root().join("backend_v2/data/inventory.json"),
                root().join("data/crafting.json"),
                &equipment_file,
            )
            .unwrap()
        };
        let catalog = load();
        let revision = catalog.rules_revision();
        let rules = ItemRules {
            no_sell: true,
            ..ItemRules::default()
        };
        for key in ["relic_kharoz", "razor_fang", "cape"] {
            catalog.edit_rules(key, rules).unwrap();
            assert_eq!(catalog.rules(key), rules);
            assert_eq!(load().rules(key), rules);
        }
        assert_eq!(catalog.rules_revision(), revision + 3);
        assert!(catalog.edit_rules("missing", rules).is_err());
        assert!(load().rules("relic_orivane").no_destroy);
    }

    #[test]
    fn edits_one_gear_tier_and_preserves_unknown_external_changes() {
        let directory = tempfile::tempdir().unwrap();
        let equipment_file = directory.path().join("equipment.json");
        fs::copy(root().join("data/equipment.json"), &equipment_file).unwrap();
        fs::write(directory.path().join(RULES_FILE), "{}").unwrap();
        let catalog = ItemCatalog::load(
            root().join("backend_v2/data/inventory.json"),
            root().join("data/crafting.json"),
            &equipment_file,
        )
        .unwrap();
        let combat = CombatCatalog::load(root().join("data")).unwrap();
        // The sword had no lifesteal before.
        let sword = draft(
            json!({"id": 11000, "name": " Test Sword ", "attack": "guard_cut_t1",
            "skill": "rend_t1", "stats": {"attack_power": 5, "defense": 1, "lifesteal": 3}}),
        );
        catalog
            .edit_gear_tier("arming_sword", 1, sword, &combat)
            .unwrap();
        let disk: IndexMap<String, GearItem> =
            serde_json::from_str(&fs::read_to_string(&equipment_file).unwrap()).unwrap();
        let tier = disk["arming_sword"].tiers["1"].clone();
        assert_eq!(tier.name, "Test Sword");
        assert_eq!(tier.id, 11000);
        assert_eq!(tier.stat("attack_power"), Some(5));
        assert_eq!(tier.stat("defense"), Some(1));
        assert_eq!(tier.stat("lifesteal"), Some(3));
        assert_eq!(tier.attack.as_deref(), Some("guard_cut_t1"));
        assert_eq!(tier.skill.as_deref(), Some("rend_t1"));
        assert_eq!(
            catalog.gear_tier("arming_sword", 1).unwrap().name,
            "Test Sword"
        );

        let tool = draft(json!({"name": "Fast Pick", "stats":
            {"resource_type": "ore", "gather_speed_ms": 1000, "gather_power": 2}}));
        catalog.edit_gear_tier("pickaxe", 1, tool, &combat).unwrap();
        let tier = catalog.gear_tier("pickaxe", 1).unwrap();
        assert_eq!(tier.stats.get("resource_type"), Some(&Value::from("ore")));
        assert_eq!(tier.stat("gather_speed_ms"), Some(1000));
        assert_eq!(tier.stat("gather_power"), Some(2));
    }

    fn draft(value: Value) -> GearDraft {
        serde_json::from_value(value).unwrap()
    }

    #[test]
    fn gear_edits_report_what_is_wrong() {
        let catalog = catalog();
        let combat = CombatCatalog::load(root().join("data")).unwrap();
        let sword = |change: Value| {
            let mut item =
                json!({"name": "Sword", "attack": "guard_cut_t1", "skill": "rend_t1", "stats": {}});
            let change = change.as_object().unwrap().clone();
            item.as_object_mut().unwrap().extend(change);
            item
        };
        let stat = |key: &str, value: Value| sword(json!({"stats": {key: value}}));
        for (key, item, error) in [
            ("missing", sword(json!({})), "Choose a valid item and tier."),
            (
                "relic_veyl",
                sword(json!({})),
                "Boss relics are cosmetic and cannot be edited.",
            ),
            (
                "arming_sword",
                sword(json!({"name": " "})),
                "The name needs 1 to 100 characters.",
            ),
            (
                "arming_sword",
                sword(json!({"id": 7})),
                "The id must stay 11000.",
            ),
            (
                "arming_sword",
                stat("luck", 1.into()),
                "Unknown item stat: luck",
            ),
            (
                "arming_sword",
                stat("gather_power", 1.into()),
                "Unknown item stat: gather_power",
            ),
            (
                "arming_sword",
                stat("attack_power", "4".into()),
                "attack_power must be a whole number.",
            ),
            (
                "arming_sword",
                stat("attack_power", 4.5.into()),
                "attack_power must be a whole number.",
            ),
            (
                "arming_sword",
                stat("max_hp", 10_001.into()),
                "max_hp must be from -1000 to 10000.",
            ),
            (
                "arming_sword",
                stat("resource_type", "ore".into()),
                "The resource_type cannot be changed.",
            ),
            (
                "arming_sword",
                sword(json!({"attack": null})),
                "A weapon needs an attack.",
            ),
            (
                "arming_sword",
                sword(json!({"skill": "nope"})),
                "Unknown ability: nope",
            ),
            (
                "arming_sword",
                sword(json!({"passives": ["bleed"]})),
                "Unknown passive: bleed",
            ),
            (
                "leather_boots",
                sword(json!({})),
                "Only a weapon can have an attack.",
            ),
            (
                "pickaxe",
                json!({"name": "Pick", "stats": {"resource_type": "ore", "gather_power": 2}}),
                "Tool swing must be 400–5000 ms and power 1–96.",
            ),
        ] {
            let result = catalog.edit_gear_tier(key, 1, draft(item), &combat);
            // Relics only have tier 6, but the reason comes first.
            assert_eq!(result.unwrap_err().to_string(), error);
        }
        assert!(serde_json::from_value::<GearDraft>(sword(json!({"color": 1}))).is_err());
    }

    /// Whatever the game ships can be saved again unchanged.
    #[test]
    fn every_shipped_tier_is_a_valid_edit() {
        let combat = CombatCatalog::load(root().join("data")).unwrap();
        for (key, item) in catalog().equipment_snapshot() {
            for tier in item.tiers.values() {
                let row = serde_json::to_value(tier).unwrap();
                let checked = draft(row.clone()).check(&key, &item.slot, tier, &combat);
                assert_eq!(
                    serde_json::to_value(checked.unwrap()).unwrap(),
                    row,
                    "{key}"
                );
            }
        }
    }
}
