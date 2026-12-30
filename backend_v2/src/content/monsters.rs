//! Monster models, population groups, private combat items, and abilities.
//!
//! Java loads the model table from eight region files while building
//! `Battle.MODELS`, then reads population groups, private items, builds, and
//! the ability book on first use. All of them are static content, so load them
//! together and keep their source order.

use std::fs;
use std::path::Path;

use indexmap::IndexMap;
use serde::Deserialize;
use serde_json::{Map, Value};

use crate::content::ContentError;
use crate::content::drops::Drops;

/// Region files merged into `Battle.MODELS`. The pines file repeats island
/// models, and Java does not include it in the model table.
pub const MODEL_REGIONS: [&str; 10] = [
    "town",
    "island",
    "graveyard",
    "desert",
    "wetlands",
    "ruins2",
    "sobioor",
    "dragon_lair",
    "cave2",
    "chest",
];

#[derive(Debug, Clone, Deserialize)]
struct ActorFile {
    actors: Vec<MonsterModel>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct MonsterModel {
    pub key: String,
    pub name: String,
    pub glb: String,
    pub height: f64,
    pub radius: f64,
    #[serde(default)]
    pub health: Option<i32>,
    #[serde(default)]
    pub speed: Option<f64>,
    #[serde(default)]
    pub wander: Option<f64>,
    #[serde(default)]
    pub count: Option<i32>,
    #[serde(default)]
    pub attack_chance: Option<f64>,
    #[serde(default, rename = "respawnSeconds")]
    pub respawn_seconds: Option<i32>,
    #[serde(default)]
    pub scale: Option<f64>,
    #[serde(default)]
    pub foot_offset: Option<f64>,
    #[serde(default)]
    pub element: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct MonsterGroup {
    pub species: String,
    pub count: i32,
    pub wander: f64,
    pub aggro: f64,
    pub leash: f64,
    #[serde(rename = "respawnSeconds")]
    pub respawn_seconds: i32,
    #[serde(default)]
    pub center: Option<[f64; 3]>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct MonsterItem {
    pub name: String,
    #[serde(default)]
    pub stats: Map<String, Value>,
    pub attack: String,
    #[serde(default)]
    pub reach: Option<f64>,
    #[serde(default)]
    pub windup_ms: Option<i32>,
    #[serde(default)]
    pub interval_ms: Option<i32>,
    #[serde(default)]
    pub base_power: Option<i32>,
    #[serde(default)]
    pub enraged_windup_ms: Option<i32>,
    #[serde(default)]
    pub enraged_interval_ms: Option<i32>,
    #[serde(default)]
    pub ward_ms: Option<i32>,
    #[serde(default)]
    pub nova_radius: Option<i32>,
    #[serde(default)]
    pub nova_power: Option<i32>,
    #[serde(default)]
    pub nova_windup_ms: Option<i32>,
    #[serde(default)]
    pub bone_prison_ms: Option<i32>,
    #[serde(default)]
    pub area_event: Option<String>,
    #[serde(default)]
    pub effect: Option<String>,
    #[serde(default)]
    pub stacks: Option<i32>,
}

impl MonsterItem {
    pub fn area_event(&self) -> &str {
        self.area_event.as_deref().unwrap_or("")
    }

    pub fn effect(&self) -> &str {
        self.effect.as_deref().unwrap_or("")
    }

    pub fn stacks(&self) -> i32 {
        self.stacks.unwrap_or(0)
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct MonsterBuildItems {
    pub name: String,
    pub items: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct MonsterBuild {
    pub build: MonsterBuildItems,
    pub items_usable_in_combat: Vec<String>,
    #[serde(default)]
    pub windup_ms: Option<i32>,
    #[serde(default)]
    pub interval_ms: Option<i32>,
    #[serde(default)]
    pub reach: Option<f64>,
    #[serde(default)]
    pub enraged_windup_ms: Option<i32>,
    #[serde(default)]
    pub enraged_interval_ms: Option<i32>,
    #[serde(default)]
    pub ward_ms: Option<i32>,
    #[serde(default)]
    pub nova_radius: Option<i32>,
    #[serde(default)]
    pub nova_power: Option<i32>,
    #[serde(default)]
    pub nova_windup_ms: Option<i32>,
    #[serde(default)]
    pub bone_prison_ms: Option<i32>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct Ability {
    #[serde(default)]
    pub name: String,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub icon: Option<String>,
    #[serde(default)]
    pub trigger_range: Option<i32>,
    #[serde(default)]
    pub resolve_range: Option<i32>,
    #[serde(default)]
    pub cast_time_ms: Option<i32>,
    #[serde(default)]
    pub execution_time_ms: Option<i32>,
    #[serde(default)]
    pub base_power: Option<i32>,
    #[serde(default)]
    pub skill_power_multiplier: Option<f64>,
    #[serde(default)]
    pub attack_power_multiplier: Option<f64>,
    #[serde(default)]
    pub cooldown_ms: Option<i32>,
    #[serde(default)]
    pub duration_ms: Option<i32>,
    #[serde(default)]
    pub target: Option<String>,
    #[serde(default)]
    pub tick_interval_ms: Option<i32>,
}

impl Ability {
    pub fn trigger_range(&self) -> i32 {
        self.trigger_range.unwrap_or(0)
    }

    pub fn resolve_range(&self) -> i32 {
        self.resolve_range.unwrap_or(0)
    }

    pub fn cast_time_ms(&self) -> i32 {
        self.cast_time_ms.unwrap_or(0)
    }

    pub fn execution_time_ms(&self) -> i32 {
        self.execution_time_ms.unwrap_or(0)
    }

    pub fn base_power(&self) -> i32 {
        self.base_power.unwrap_or(0)
    }

    pub fn skill_power_multiplier(&self) -> f64 {
        self.skill_power_multiplier.unwrap_or(0.0)
    }

    pub fn attack_power_multiplier(&self) -> f64 {
        self.attack_power_multiplier.unwrap_or(0.0)
    }

    pub fn cooldown_ms(&self) -> i32 {
        self.cooldown_ms.unwrap_or(0)
    }

    pub fn duration_ms(&self) -> i32 {
        self.duration_ms.unwrap_or(0)
    }

    pub fn tick_interval_ms(&self) -> i32 {
        self.tick_interval_ms.unwrap_or(0)
    }
}

#[derive(Debug, Clone)]
pub struct MonsterCatalog {
    models: IndexMap<String, MonsterModel>,
    groups: IndexMap<String, Vec<MonsterGroup>>,
    private_items: IndexMap<String, MonsterItem>,
    builds: IndexMap<String, MonsterBuild>,
    abilities: IndexMap<String, Ability>,
    sites: IndexMap<String, Vec<[f64; 2]>>,
    drops: Drops,
}

impl MonsterCatalog {
    pub fn load(
        data_dir: impl AsRef<Path>,
        content_dir: impl AsRef<Path>,
    ) -> Result<Self, ContentError> {
        let data_dir = data_dir.as_ref();
        let content_dir = content_dir.as_ref();

        let mut models = IndexMap::new();
        for region in MODEL_REGIONS {
            let file: ActorFile = read(
                &data_dir.join(format!("{region}_monsters.json")),
                "monster actor file",
            )?;
            for model in file.actors {
                models.insert(model.key.clone(), model);
            }
        }
        let groups: IndexMap<String, Vec<MonsterGroup>> = read(
            &content_dir.join("monsters.json"),
            "monster population groups",
        )?;
        let private_items: IndexMap<String, MonsterItem> = read(
            &content_dir.join("monster_items.json"),
            "private monster items",
        )?;
        let builds: IndexMap<String, MonsterBuild> =
            read(&content_dir.join("monster_builds.json"), "monster builds")?;
        let abilities: IndexMap<String, Ability> =
            read(&data_dir.join("abilities.json"), "ability book")?;
        let sites: IndexMap<String, Vec<[f64; 2]>> =
            read(&data_dir.join("monster_sites.json"), "monster sites")?;

        Ok(Self {
            models,
            groups,
            private_items,
            builds,
            abilities,
            sites,
            drops: Drops::load(content_dir)?,
        })
    }

    pub fn drops(&self) -> &Drops {
        &self.drops
    }

    pub fn with_drops(&self, drops: Drops) -> Self {
        Self {
            drops,
            ..self.clone()
        }
    }

    pub fn models(&self) -> &IndexMap<String, MonsterModel> {
        &self.models
    }

    pub fn model(&self, species: &str) -> Option<&MonsterModel> {
        self.models.get(species)
    }

    pub fn groups(&self) -> &IndexMap<String, Vec<MonsterGroup>> {
        &self.groups
    }

    pub fn groups_for(&self, region: &str) -> Option<&[MonsterGroup]> {
        self.groups.get(region).map(Vec::as_slice)
    }

    pub fn private_items(&self) -> &IndexMap<String, MonsterItem> {
        &self.private_items
    }

    pub fn private_item(&self, name: &str) -> Option<&MonsterItem> {
        self.private_items.get(name)
    }

    pub fn builds(&self) -> &IndexMap<String, MonsterBuild> {
        &self.builds
    }

    pub fn build(&self, species: &str) -> Option<&MonsterBuild> {
        self.builds.get(species)
    }

    pub fn abilities(&self) -> &IndexMap<String, Ability> {
        &self.abilities
    }

    pub fn ability(&self, key: &str) -> Option<&Ability> {
        self.abilities.get(key)
    }

    pub fn sites(&self) -> &IndexMap<String, Vec<[f64; 2]>> {
        &self.sites
    }

    pub fn sites_for(&self, species: &str) -> Option<&[[f64; 2]]> {
        self.sites.get(species).map(Vec::as_slice)
    }
}

fn read<T: for<'de> Deserialize<'de>>(path: &Path, label: &str) -> Result<T, ContentError> {
    let text = fs::read_to_string(path)?;
    serde_json::from_str(&text)
        .map_err(|error| ContentError::Json(format!("{label} {path:?}: {error}")))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::content::items::{ItemCatalog, OfferGroup};
    use std::path::PathBuf;

    fn root() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
    }

    fn catalog() -> MonsterCatalog {
        let root = root();
        MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap()
    }

    #[test]
    fn checked_in_monster_catalogs_load_the_java_shapes() {
        let catalog = catalog();
        assert_eq!(catalog.models().len(), 71);
        assert_eq!(catalog.groups().len(), 10);
        assert_eq!(catalog.groups().values().map(Vec::len).sum::<usize>(), 74);
        assert_eq!(catalog.private_items().len(), 28);
        assert_eq!(catalog.builds().len(), 76);
        assert_eq!(catalog.abilities().len(), 406);
        assert_eq!(catalog.sites().len(), 45);

        let bee = catalog.model("bee").unwrap();
        assert_eq!(bee.name, "Meadow Bee");
        assert_eq!(bee.radius, 0.33);
        assert_eq!(bee.health, Some(32));
        assert_eq!(bee.speed, Some(2.0));
        assert_eq!(bee.respawn_seconds, Some(20));
        assert!(bee.glb.ends_with("assets/models/monsters/bee.glb"));
        assert!(catalog.model("dragon").is_none());
        let dragon = catalog.model("black_dragon").unwrap();
        assert_eq!(dragon.health, Some(48_000));
        assert_eq!(dragon.element.as_deref(), Some("Void"));

        let town = catalog.groups_for("town").unwrap();
        assert_eq!(town.len(), 19);
        assert_eq!(town[0].species, "bee");
        assert_eq!(town[0].count, 0);
        assert_eq!(town[0].leash, 14.0);
        let dragon_group = catalog
            .groups_for("dragon_lair")
            .unwrap()
            .iter()
            .find(|group| group.species == "black_dragon")
            .unwrap();
        assert_eq!(dragon_group.center, Some([0.0, 0.0, -4.0]));

        let needle = catalog.private_item("needle_dive_t1").unwrap();
        assert_eq!(needle.attack, "needle_dive");
        assert_eq!(needle.reach, Some(1.55));
        assert_eq!(needle.windup_ms, Some(450));
        assert_eq!(needle.interval_ms, Some(1800));
        assert_eq!(needle.base_power, Some(9));

        let bee_build = catalog.build("bee").unwrap();
        assert_eq!(bee_build.build.items, ["needle_dive_t1"]);
        assert_eq!(bee_build.items_usable_in_combat, ["needle_dive_t1"]);
        let khepra = catalog.build("khepra").unwrap();
        assert_eq!(khepra.windup_ms, Some(1200));
        assert_eq!(khepra.interval_ms, Some(2850));
        assert_eq!(khepra.reach, Some(6.0));

        let melee = catalog.ability("melee_auto_attack").unwrap();
        assert_eq!(melee.trigger_range(), 2);
        assert_eq!(melee.resolve_range(), 3);
        assert_eq!(melee.execution_time_ms(), 800);
        assert_eq!(melee.base_power(), 5);
        assert_eq!(melee.attack_power_multiplier(), 1.0);
        assert_eq!(melee.skill_power_multiplier(), 0.0);
        let guard_cut = catalog.ability("guard_cut").unwrap();
        assert_eq!(guard_cut.duration_ms(), 5000);
        assert_eq!(guard_cut.target.as_deref(), Some("enemy"));
        assert_eq!(guard_cut.trigger_range(), 0);

        let sites = catalog.sites_for("vorrakh").unwrap();
        assert_eq!(sites.len(), 3);
        assert_eq!(sites[0], [-33.75, 30.75]);
    }

    #[test]
    fn every_population_group_and_build_resolves_to_models_and_items() {
        let root = root();
        let monsters = catalog();
        let items = ItemCatalog::load(
            root.join("backend_v2/data/inventory.json"),
            root.join("data/crafting.json"),
            root.join("data/equipment.json"),
        )
        .unwrap();

        for groups in monsters.groups().values() {
            for group in groups {
                assert!(
                    monsters.model(&group.species).is_some(),
                    "missing model for {}",
                    group.species
                );
            }
        }
        for species in monsters.models().keys() {
            assert!(
                monsters.build(species).is_some(),
                "model without a build: {species}"
            );
        }
        for (species, build) in monsters.builds() {
            for name in build
                .build
                .items
                .iter()
                .chain(build.items_usable_in_combat.iter())
            {
                if monsters.private_item(name).is_some() {
                    continue;
                }
                let (base, tier) = name.rsplit_once("_t").unwrap();
                let tier: i32 = tier.parse().unwrap();
                assert!(
                    (1..=6).contains(&tier),
                    "{species} uses {name} outside the gear tier range"
                );
                assert!(
                    items.gear_item(base).is_some(),
                    "{species} uses unknown gear {name}"
                );
            }
        }
        for (name, private) in monsters.private_items() {
            if private.effect().is_empty() {
                continue;
            }
            assert!(
                monsters.ability(private.effect()).is_some(),
                "private item {name} has unknown effect {}",
                private.effect()
            );
            assert!(private.stacks() >= 1);
        }
        assert!(
            items
                .offer(OfferGroup::Recipes, "arming_sword_t1")
                .is_some()
        );
    }
}
