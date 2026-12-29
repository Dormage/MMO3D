//! Spawn slots for the static monster groups and the map editor's layout.
//!
//! The population service keeps the home point, leash, and respawn timer for
//! each slot. It never creates combat actors itself. A population due event
//! asks for ready spawns and the event loop turns them into spawn events.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

use crate::content::monsters::{MonsterCatalog, MonsterGroup};
use crate::content::regions;
use crate::game::models::nav::{NavigationMap, Point};
use crate::game::models::position::{WorldPosition, java_round};
use crate::game::models::safe_zone::SafeZone;
use crate::game::models::spawn_area::{Spacing, SpawnArea, polygon_contains, settle};
use crate::game::models::teleport::in_ring;
use crate::game::models::world_edit::WorldEditError;
use crate::game::services::world::World;
use crate::ids::uuid_v4;

/// Delay between a monster death and its replacement, in ticks per second.
pub const RESPAWN_TICK_SCALE: u64 = 100;

/// Retaliate-only species. They stay in the catalog with zero active count.
pub const PASSIVE: [&str; 19] = [
    "bee",
    "bear",
    "bear_cub",
    "piglet",
    "mole",
    "elephant_calf",
    "mama_elephant",
    "papa_elephant",
    "duck",
    "lamb",
    "deer",
    "peacock",
    "wolf",
    "chest_t1",
    "chest_t2",
    "chest_t3",
    "chest_t4",
    "chest_t5",
    "chest_t6",
];

/// Bosses drop a Primordial Shard instead.
pub(crate) const BOSSES: [&str; 11] = [
    "orivane",
    "veyl",
    "kharoz",
    "vorrakh",
    "ossivar",
    "prismarch",
    "azure_dragon",
    "eclipse_seraph",
    "rimefang",
    "vesperion",
    "black_dragon",
];

/// Whether a looted creature or chest gives Knowledge Essence.
pub fn drops_essence(species: &str) -> bool {
    !BOSSES.contains(&species)
}

/// Treasure chests, lowest tier first. They spawn like monsters, but a hero
/// opens them by walking up to them instead of fighting them. The map editor
/// places them with the resources.
pub const CHESTS: [&str; 6] = [
    "chest_t1", "chest_t2", "chest_t3", "chest_t4", "chest_t5", "chest_t6",
];

pub fn is_chest(species: &str) -> bool {
    species.starts_with("chest_t")
}

#[derive(Debug, Clone)]
pub struct MonsterSpawnSpec {
    pub id: i64,
    pub species: String,
    pub region: String,
    pub point: Point,
    pub aggro: f64,
    pub leash: f64,
    pub wander: f64,
}

#[derive(Debug, Clone)]
struct Slot {
    id: Option<i64>,
    species: String,
    region: String,
    area_id: i32,
    home: Point,
    has_home: bool,
    sites: Arc<Vec<Point>>,
    aggro: f64,
    leash: f64,
    wander: f64,
    respawn_ticks: u64,
    alive: bool,
    dormant: bool,
    due: u64,
}

#[derive(Debug, Clone)]
struct Pool {
    group: MonsterGroup,
    sites: Vec<Point>,
}

#[derive(Debug, Clone)]
struct Allocation {
    id: i32,
    pool: Pool,
}

/// A living slot whose actor fields changed while keeping the same actor id.
#[derive(Debug, Clone)]
pub struct SlotChange {
    pub id: i64,
    pub home: Point,
    pub aggro: f64,
    pub leash: f64,
    pub wander: f64,
}

/// Actors removed or updated by a layout change.
#[derive(Debug, Default)]
pub struct LayoutChanges {
    pub removed: Vec<i64>,
    pub survivors: Vec<SlotChange>,
}

/// Treasure chests of one map, from its resource layout. All tiers have the
/// same spawn points.
#[derive(Debug, Clone, Default)]
pub struct ChestLayout {
    pub pools: IndexMap<String, ChestPool>,
}

#[derive(Debug, Clone)]
pub struct ChestPool {
    pub sites: Vec<Point>,
    pub count: i32,
    pub respawn_seconds: i32,
}

/// Homes of living monsters in cells of 1 m, to find close ones quickly.
#[derive(Default)]
struct Homes(HashMap<(i32, i32), Vec<Point>>);

impl Homes {
    fn cell(point: Point) -> (i32, i32) {
        (point.x.div_euclid(1000), point.y.div_euclid(1000))
    }

    fn add(&mut self, point: Point) {
        self.0.entry(Self::cell(point)).or_default().push(point);
    }

    fn near(&self, point: Point) -> bool {
        let (x, y) = Self::cell(point);
        (x - 1..=x + 1)
            .flat_map(|x| (y - 1..=y + 1).map(move |y| (x, y)))
            .filter_map(|cell| self.0.get(&cell))
            .flatten()
            .any(|home| crate::game::combat::core::geometry::distance(*home, point) <= 1.0)
    }
}

/// New numbers for one spawn polygon, or for the loose points of a species
/// when `area` is 0.
#[derive(Debug, Clone, Deserialize)]
pub struct SpawnChange {
    pub region: String,
    pub revision: String,
    pub species: String,
    pub area: i32,
    pub points: usize,
    pub count: i32,
}

struct RegionPopulation {
    region: String,
    slots: Vec<Slot>,
    /// Creatures with essence that came back since the last count.
    respawned: i64,
    next_id: i64,
    awakened: bool,
    /// Middles of the safe rings around teleports. Monsters skip spawn points
    /// there.
    rings: Vec<[f64; 2]>,
    /// Catalog values of the treasure chests, and where the resource layout
    /// put them.
    chest_groups: IndexMap<String, MonsterGroup>,
    chests: ChestLayout,
    /// Chests from a file saved before they moved to the resource layout.
    old_chests: Option<MonsterLayoutDraft>,
    defaults: IndexMap<String, MonsterGroup>,
    layout: IndexMap<String, Pool>,
    native_species: Vec<String>,
    territories: BTreeMap<String, Vec<Vec<f64>>>,
    areas: Vec<SpawnArea>,
    revision: String,
    placement_ground: HashSet<i32>,
    pending: Option<Vec<Allocation>>,
    override_file: Option<PathBuf>,
    previous_file: Option<String>,
}

/// Editor draft for one region.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MonsterSettings {
    #[serde(default)]
    pub count: i32,
    #[serde(default)]
    pub aggro: f64,
    #[serde(default)]
    pub wander: f64,
    #[serde(default, rename = "respawnSeconds")]
    pub respawn_seconds: i32,
}

/// Java `MonsterPopulation.Layout`.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct MonsterLayoutDraft {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub revision: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sites: Option<IndexMap<String, Option<Vec<Option<Vec<f64>>>>>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub paint: Option<IndexMap<String, Option<Vec<Option<Vec<f64>>>>>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub settings: Option<IndexMap<String, Option<MonsterSettings>>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub areas: Option<Vec<Option<SpawnArea>>>,
}

struct Validated {
    next: IndexMap<String, Pool>,
    territories: BTreeMap<String, Vec<Vec<f64>>>,
}

/// Spawn state keyed by region name.
pub struct MonsterPopulation {
    regions: indexmap::IndexMap<String, RegionPopulation>,
}

impl MonsterPopulation {
    /// Build the active populations without an editor. This is the static
    /// world used by tests and by the initial content load.
    pub fn new(world: &World, catalog: &MonsterCatalog) -> Self {
        let mut result = indexmap::IndexMap::new();
        for region in regions::ALL {
            let Some(map) = world.map(region) else {
                continue;
            };
            let Some(groups) = catalog.groups_for(region) else {
                continue;
            };
            if !groups.iter().any(|group| group.count > 0) {
                continue;
            }
            result.insert(
                region.to_string(),
                build_region(region, map, groups, catalog, None),
            );
        }
        Self { regions: result }
    }

    /// Load every region population with the admin editor files. The catalog
    /// still lists every species, but only saved layouts create spawn slots.
    pub fn with_editor(
        world: &World,
        catalog: &MonsterCatalog,
        directory: &Path,
    ) -> anyhow::Result<Self> {
        let global = global_catalog(catalog);
        let mut result = indexmap::IndexMap::new();
        for region in regions::ALL {
            let Some(map) = world.map(region) else {
                continue;
            };
            let groups: &[MonsterGroup] = catalog.groups_for(region).unwrap_or(&[]);
            let mut population = build_region(region, map, &[], catalog, Some(directory));
            population.seed_catalog(groups);
            population.expand_catalog(&global);
            population
                .enable_editor(directory, map, catalog)
                .map_err(|error| match error {
                    WorldEditError::Invalid(message) => anyhow::anyhow!(message),
                    WorldEditError::Io(error) => anyhow::Error::new(error),
                })?;
            result.insert(region.to_string(), population);
        }
        Ok(Self { regions: result })
    }

    /// Regions with a population object. The editor exposes every map.
    pub fn regions(&self) -> Vec<String> {
        self.regions.keys().cloned().collect()
    }

    /// Whether the dragon lair has been pulled awake.
    pub fn awakened(&self, region: &str) -> bool {
        self.regions
            .get(region)
            .is_some_and(|population| population.awakened)
    }

    pub fn set_awakened(&mut self, region: &str, awake: bool) {
        if let Some(population) = self.regions.get_mut(region) {
            population.awakened = awake;
        }
    }

    /// Creatures with essence that came back since the last call, per map.
    pub fn take_respawned(&mut self) -> Vec<(String, i64)> {
        self.regions
            .iter_mut()
            .map(|(region, population)| (region.clone(), std::mem::take(&mut population.respawned)))
            .collect()
    }

    /// Creatures that drop essence on a map, and how many could be looted per
    /// hour. The brood only comes when the dragon calls.
    pub fn essence_capacity(&self, region: &str) -> (usize, f64) {
        let Some(population) = self.regions.get(region) else {
            return (0, 0.0);
        };
        let rates: Vec<f64> = population
            .slots
            .iter()
            .filter(|slot| drops_essence(&slot.species))
            .filter(|slot| !slot.species.starts_with("black_dragon_brood_"))
            .map(|slot| 360_000.0 / slot.respawn_ticks.max(1) as f64)
            .collect();
        (rates.len(), rates.iter().fold(0.0, |all, rate| all + rate))
    }

    /// Slots that are dead and due at the given tick.
    pub fn due(&mut self, region: &str, tick: u64) -> Vec<MonsterSpawnSpec> {
        let Some(population) = self.regions.get_mut(region) else {
            return Vec::new();
        };
        population.spawn_ready(tick, false)
    }

    /// Record a monster death. Returns the region and the next spawn tick.
    ///
    /// The lair brood does not respawn on its own. The dragon summons it
    /// again after the shared brood clock allows another call.
    pub fn died(&mut self, id: i64, tick: u64) -> Option<(String, u64)> {
        for (region, population) in self.regions.iter_mut() {
            for slot in population.slots.iter_mut() {
                if slot.id == Some(id) && slot.alive {
                    slot.id = None;
                    slot.alive = false;
                    if slot.species.starts_with("black_dragon_brood_")
                        && population.region == "dragon_lair"
                    {
                        slot.dormant = true;
                        slot.due = u64::MAX;
                    } else {
                        slot.dormant = false;
                        slot.due = tick.saturating_add(slot.respawn_ticks);
                    }
                    return Some((region.clone(), slot.due));
                }
            }
        }
        None
    }

    /// Put every dormant lair brood slot back on the map.
    ///
    /// Java's `summonBrood` calls `spawn` for brood slots only and ignores
    /// their due time. Other dead monsters keep their normal respawn timers.
    /// Returns the spawns and the earliest remaining due tick.
    pub fn summon_brood(&mut self, tick: u64) -> (Vec<MonsterSpawnSpec>, Option<u64>) {
        let Some(population) = self.regions.get_mut("dragon_lair") else {
            return (Vec::new(), None);
        };
        let spawns = population.spawn_ready(tick, true);
        // A brood slot that could not find a free site gets Java's retry due
        // on the normal advance path. Other dead monsters keep their timers.
        let next_due = population
            .slots
            .iter()
            .filter(|slot| {
                slot.species.starts_with("black_dragon_brood_") && !slot.alive && !slot.dormant
            })
            .map(|slot| slot.due)
            .min();
        (spawns, next_due)
    }

    /// Remove every living lair brood actor. Returns the actor ids to remove
    /// from the combat world.
    pub fn dismiss_brood(&mut self) -> Vec<i64> {
        let Some(population) = self.regions.get_mut("dragon_lair") else {
            return Vec::new();
        };
        let mut ids = Vec::new();
        for slot in &mut population.slots {
            if !slot.species.starts_with("black_dragon_brood_") {
                continue;
            }
            if let Some(id) = slot.id.take() {
                ids.push(id);
            }
            slot.alive = false;
            slot.dormant = true;
            slot.due = u64::MAX;
        }
        ids
    }

    /// The earliest pending respawn in a region.
    pub fn next_due(&self, region: &str) -> Option<u64> {
        self.regions.get(region).and_then(|population| {
            population
                .slots
                .iter()
                .filter(|slot| !slot.alive && !slot.dormant)
                .map(|slot| slot.due)
                .min()
        })
    }

    pub fn slots_for(&self, region: &str) -> usize {
        self.regions
            .get(region)
            .map_or(0, |population| population.slots.len())
    }

    pub fn alive_for(&self, region: &str) -> usize {
        self.regions.get(region).map_or(0, |population| {
            population.slots.iter().filter(|slot| slot.alive).count()
        })
    }

    pub fn has_region(&self, region: &str) -> bool {
        self.regions.contains_key(region)
    }

    /// Spawned slots in slot order, matching Java's population snapshot.
    pub fn spawned(&self, region: &str) -> Vec<(i64, String)> {
        self.regions
            .get(region)
            .map_or_else(Vec::new, |population| {
                population
                    .slots
                    .iter()
                    .filter_map(|slot| {
                        (slot.alive && slot.id.is_some())
                            .then(|| (slot.id.unwrap(), slot.species.clone()))
                    })
                    .collect()
            })
    }

    pub fn editor_regions(&self) -> Vec<String> {
        self.regions.keys().cloned().collect()
    }

    pub fn editor_layout(&self, region: &str) -> Option<Value> {
        self.regions
            .get(region)
            .map(RegionPopulation::editor_layout)
    }

    /// Spawn point counts by species, then by region.
    pub fn placements(&self) -> BTreeMap<String, BTreeMap<String, usize>> {
        let mut result: BTreeMap<String, BTreeMap<String, usize>> = BTreeMap::new();
        for (region, population) in &self.regions {
            let monsters = population
                .layout
                .iter()
                .map(|(species, pool)| (species, pool.sites.len()));
            let chests = population
                .chests
                .pools
                .iter()
                .filter(|(_, pool)| pool.count > 0)
                .map(|(species, pool)| (species, pool.sites.len()));
            for (species, sites) in monsters.chain(chests).filter(|(_, sites)| *sites > 0) {
                *result
                    .entry(species.clone())
                    .or_default()
                    .entry(region.clone())
                    .or_default() += sites;
            }
        }
        result
    }

    /// The layout revision of a map, and its monsters that never attack first.
    pub fn calm(&self, region: &str) -> Option<(&str, Vec<&str>)> {
        let population = self.regions.get(region)?;
        let calm = population
            .layout
            .iter()
            .filter(|(name, pool)| pool.group.aggro == 0.0 && !is_chest(name))
            .map(|(name, _)| name.as_str());
        Some((&population.revision, calm.collect()))
    }

    /// Points, limits and living monsters of every species on every map.
    pub fn spawn_summary(&self) -> Value {
        let regions = self.regions.iter();
        let maps: serde_json::Map<String, Value> = regions
            .map(|(region, population)| (region.clone(), population.spawn_summary()))
            .collect();
        Value::Object(maps)
    }

    /// The layout of a map with other numbers for one polygon. New points are
    /// scattered over free ground inside it. Save it with `save_layout`.
    pub fn resized(
        &self,
        world: &World,
        change: &SpawnChange,
    ) -> Result<MonsterLayoutDraft, WorldEditError> {
        let region = change.region.as_str();
        let (Some(population), Some(map)) = (self.regions.get(region), world.map(region)) else {
            return Err(WorldEditError::invalid(format!("Unknown map: {region}")));
        };
        if change.revision != population.revision {
            return Err(WorldEditError::invalid(
                "Map changed. Reload before saving.",
            ));
        }
        population.resized(world, map, change)
    }

    /// Apply pending allocation changes and report actor removals and updates.
    pub fn apply_pending(&mut self, region: &str, targeted: &HashSet<i64>) -> LayoutChanges {
        let Some(population) = self.regions.get_mut(region) else {
            return LayoutChanges::default();
        };
        population.apply_pending(targeted)
    }

    /// Why these safe zones cannot sit next to the saved monster layout.
    pub fn safe_conflict(&self, region: &str, zones: &[SafeZone]) -> Option<String> {
        let population = self.regions.get(region)?;
        safe_conflict(zones, population.layout.values(), population.areas.iter())
    }

    /// Take a living monster off the map. Its slot spawns again at once.
    pub fn evict(&mut self, region: &str, id: i64) {
        let Some(slot) = self
            .regions
            .get_mut(region)
            .and_then(|population| population.slots.iter_mut().find(|slot| slot.id == Some(id)))
        else {
            return;
        };
        slot.id = None;
        slot.alive = false;
        // Only the dragon calls its brood back.
        slot.dormant = region == "dragon_lair" && slot.species.starts_with("black_dragon_brood_");
        slot.due = if slot.dormant { u64::MAX } else { 0 };
    }

    /// Keep new monsters out of the rings around teleports.
    pub fn set_rings(&mut self, region: &str, rings: Vec<[f64; 2]>) {
        if let Some(population) = self.regions.get_mut(region) {
            population.rings = rings;
        }
    }

    /// Whether a point is in a place the editor may spawn monsters.
    pub fn permits_spawn(&self, region: &str, map: &NavigationMap, point: Point) -> bool {
        self.regions
            .get(region)
            .is_some_and(|population| population.permits_spawn(map, point))
    }

    /// Seconds until an opened chest comes back, unless the editor changed it.
    pub fn chest_respawn(&self, region: &str, species: &str) -> i32 {
        self.regions
            .get(region)
            .and_then(|population| population.chest_groups.get(species))
            .map_or(600, |group| group.respawn_seconds)
    }

    /// Chests that an older monster layout file of this map still holds.
    pub fn old_chests(&self, region: &str) -> Option<&MonsterLayoutDraft> {
        self.regions.get(region)?.old_chests.as_ref()
    }

    /// Use the chests of a checked resource layout. They appear with the next
    /// population event of the map.
    pub fn place_chests(&mut self, region: &str, chests: ChestLayout) {
        if let Some(population) = self.regions.get_mut(region) {
            population.chests = chests;
            population.allocate();
        }
    }

    /// Save an editor layout after validating it against the current state.
    pub fn save_layout(
        &mut self,
        world: &World,
        region: &str,
        mut draft: MonsterLayoutDraft,
    ) -> Result<Value, WorldEditError> {
        let Some(population) = self.regions.get_mut(region) else {
            return Err(WorldEditError::invalid(format!("Unknown map: {region}")));
        };
        let Some(map) = world.map(region) else {
            return Err(WorldEditError::invalid(format!("Unknown map: {region}")));
        };
        if draft.revision.as_deref() != Some(population.revision.as_str()) {
            return Err(WorldEditError::invalid(
                "Map changed. Reload before saving.",
            ));
        }
        let validated = population.validate(&mut draft, map)?;
        let areas = draft.areas.iter().flatten().flatten();
        if let Some(message) =
            safe_conflict(world.safe_zones(region), validated.next.values(), areas)
        {
            return Err(WorldEditError::invalid(message));
        }
        let Some(override_file) = population.override_file.as_ref() else {
            return Err(WorldEditError::Io(std::io::Error::new(
                std::io::ErrorKind::NotFound,
                "no editor file configured",
            )));
        };
        if let Some(parent) = override_file.parent() {
            fs::create_dir_all(parent)?;
        }
        let current = if override_file.exists() {
            Some(fs::read_to_string(override_file)?)
        } else {
            None
        };
        if population.previous_file != current {
            return Err(WorldEditError::invalid(
                "Layout changed externally. Restart and reload.",
            ));
        }
        let json = serde_json::to_string(&draft).map_err(|error| {
            WorldEditError::Io(std::io::Error::new(std::io::ErrorKind::InvalidData, error))
        })?;
        let parent = override_file
            .parent()
            .ok_or_else(|| WorldEditError::Io(std::io::Error::other("layout has no parent")))?;
        let temp = parent.join(format!("layout-{}.tmp", uuid_v4()));
        fs::write(&temp, &json)?;
        let result = fs::rename(&temp, override_file);
        if result.is_err() {
            let _ = fs::remove_file(&temp);
        }
        result?;
        population.previous_file = Some(json);
        population.install(&draft, validated);
        Ok(population.editor_layout())
    }
}

impl RegionPopulation {
    /// Spawn ready slots. `brood_only` mirrors Java's `summonBrood`, which
    /// ignores due times and touches only lair brood slots.
    fn spawn_ready(&mut self, tick: u64, brood_only: bool) -> Vec<MonsterSpawnSpec> {
        let region = self.region.clone();
        let mut occupied = Homes::default();
        for slot in self.slots.iter().filter(|slot| slot.alive) {
            occupied.add(slot.home);
        }
        let mut spawns = Vec::new();
        let mut free: Vec<Point> = Vec::new();
        let mut free_for: Option<Arc<Vec<Point>>> = None;
        for slot in self.slots.iter_mut() {
            let brood = slot.species.starts_with("black_dragon_brood_") && region == "dragon_lair";
            if brood_only {
                if !brood || slot.alive {
                    continue;
                }
                slot.dormant = false;
            } else if slot.alive || slot.dormant || slot.due > tick {
                continue;
            }
            let chest = is_chest(&slot.species);
            // Monsters of one area share their points, which lie more than 2 m
            // apart, so a new home only takes itself off the list.
            if !free_for
                .as_ref()
                .is_some_and(|sites| Arc::ptr_eq(sites, &slot.sites))
            {
                free = slot.sites.to_vec();
                free.retain(|site| {
                    (chest || !in_ring(&self.rings, *site)) && !occupied.near(*site)
                });
                free_for = Some(slot.sites.clone());
            }
            if free.is_empty() {
                slot.due = tick.saturating_add(100);
                continue;
            }
            // The last home is only used again when nothing else is free.
            let last = if free.len() > 1 && slot.has_home {
                free.iter().position(|site| *site == slot.home)
            } else {
                None
            };
            self.next_id += 1;
            let next_id = self.next_id;
            let choices = free.len() - usize::from(last.is_some());
            let mut index = (tick
                .wrapping_mul(6_364_136_223_846_793_005)
                .wrapping_add(next_id.unsigned_abs())
                % choices as u64) as usize;
            if last.is_some_and(|last| index >= last) {
                index += 1;
            }
            slot.home = free.remove(index);
            occupied.add(slot.home);
            slot.id = Some(next_id);
            slot.alive = true;
            slot.dormant = false;
            if slot.due > 0 && drops_essence(&slot.species) {
                self.respawned += 1;
            }
            slot.due = 0;
            spawns.push(MonsterSpawnSpec {
                id: next_id,
                species: slot.species.clone(),
                region: slot.region.clone(),
                point: slot.home,
                aggro: slot.aggro,
                leash: slot.leash,
                wander: slot.wander,
            });
        }
        spawns
    }

    fn permits_spawn(&self, map: &NavigationMap, point: Point) -> bool {
        let id = map.surface(point, 0);
        id >= 0
            && self.placement_ground.contains(&id)
            && (self.region != "dragon_lair" || in_lair_chamber(point))
    }

    /// Only one of these can live at a time, such as a boss.
    fn single(&self, species: &str) -> bool {
        self.defaults
            .get(species)
            .is_some_and(|base| base.count == 1)
    }

    fn spawn_summary(&self) -> Value {
        let mut alive: HashMap<&str, usize> = HashMap::new();
        for slot in self.slots.iter().filter(|slot| slot.alive) {
            *alive.entry(slot.species.as_str()).or_default() += 1;
        }
        let mut species = serde_json::Map::new();
        for (name, pool) in &self.layout {
            let living = alive.get(name.as_str()).copied().unwrap_or(0);
            if pool.sites.is_empty() && living == 0 {
                continue;
            }
            let mut loose = pool.sites.len();
            let mut areas = Vec::new();
            for area in &self.areas {
                if area.species.as_deref() == Some(name) {
                    let points = area.indices.as_ref().map_or(0, Vec::len);
                    loose = loose.saturating_sub(points);
                    areas.push(json!({ "id": area.id, "points": points, "count": area.count }));
                }
            }
            if loose > 0 {
                areas.push(json!({ "id": 0, "points": loose, "count": pool.group.count }));
            }
            species.insert(
                name.clone(),
                json!({ "alive": living, "areas": areas, "single": self.single(name) }),
            );
        }
        json!({ "revision": self.revision, "species": species })
    }

    fn resized(
        &self,
        world: &World,
        map: &NavigationMap,
        change: &SpawnChange,
    ) -> Result<MonsterLayoutDraft, WorldEditError> {
        let species = change.species.as_str();
        let Some(pool) = self.layout.get(species) else {
            return Err(WorldEditError::invalid(format!(
                "Unknown monster: {species}"
            )));
        };
        if change.count < 0 || change.count as usize > change.points {
            return Err(WorldEditError::invalid(
                "The maximum must be from 0 to the number of points.",
            ));
        }
        if self.single(species) && change.count > 1 {
            return Err(WorldEditError::invalid(format!(
                "Only one {species} per encounter."
            )));
        }
        let mut points = pool.sites.clone();
        let mut areas = self.areas.clone();
        let mut manual = pool.group.count;
        if change.area == 0 {
            let claimed: usize = areas
                .iter()
                .filter(|area| area.species.as_deref() == Some(species))
                .map(|area| area.indices.as_ref().map_or(0, Vec::len))
                .sum();
            if change.points != points.len() - claimed {
                return Err(WorldEditError::invalid(
                    "Points placed by hand can only be changed in the map editor.",
                ));
            }
            manual = change.count;
        } else {
            let Some(at) = areas.iter().position(|area| {
                area.id == change.area && area.species.as_deref() == Some(species)
            }) else {
                return Err(WorldEditError::invalid("This polygon no longer exists."));
            };
            if change.points == 0 {
                return Err(WorldEditError::invalid(
                    "A polygon needs at least 1 point. Delete it in the map editor.",
                ));
            }
            areas[at].count = change.count;
            let mut indices = areas[at].indices.clone().unwrap_or_default();
            if change.points < indices.len() {
                let gone: HashSet<i32> = indices.drain(change.points..).collect();
                areas[at].indices = Some(indices);
                // The lists of all polygons count from the start of the points.
                let mut place = Vec::with_capacity(points.len());
                let mut kept = Vec::with_capacity(points.len());
                for (index, point) in points.iter().enumerate() {
                    place.push(kept.len() as i32);
                    if !gone.contains(&(index as i32)) {
                        kept.push(*point);
                    }
                }
                for area in &mut areas {
                    if area.species.as_deref() == Some(species) {
                        for index in area.indices.iter_mut().flatten() {
                            *index = place[*index as usize];
                        }
                    }
                }
                points = kept;
            } else {
                let missing = change.points - indices.len();
                let added = self.scatter(world, map, &areas[at], missing)?;
                for point in added {
                    indices.push(points.len() as i32);
                    points.push(point);
                }
                areas[at].indices = Some(indices);
            }
        }
        let sites = self.layout.iter().map(|(name, pool)| {
            let list = if name == species {
                &points
            } else {
                &pool.sites
            };
            let list = list.iter().map(|point| {
                Some(vec![
                    f64::from(point.x) / 1000.0,
                    f64::from(point.y) / 1000.0,
                ])
            });
            (name.clone(), Some(list.collect()))
        });
        let settings = self.layout.iter().map(|(name, pool)| {
            let settings = MonsterSettings {
                count: if name == species {
                    manual
                } else {
                    pool.group.count
                },
                aggro: pool.group.aggro,
                wander: pool.group.wander,
                respawn_seconds: pool.group.respawn_seconds,
            };
            (name.clone(), Some(settings))
        });
        let paint = self.territories.iter().map(|(name, circles)| {
            let circles = circles.iter().cloned().map(Some).collect();
            (name.clone(), Some(circles))
        });
        Ok(MonsterLayoutDraft {
            revision: Some(self.revision.clone()),
            sites: Some(sites.collect()),
            paint: Some(paint.collect()),
            settings: Some(settings.collect()),
            areas: Some(areas.into_iter().map(Some).collect()),
        })
    }

    /// Free spawn points inside a polygon, spread like in the map editor.
    fn scatter(
        &self,
        world: &World,
        map: &NavigationMap,
        area: &SpawnArea,
        many: usize,
    ) -> Result<Vec<Point>, WorldEditError> {
        if many == 0 {
            return Ok(Vec::new());
        }
        let outline = area.shape().map_err(WorldEditError::invalid)?;
        let mut used = Spacing::default();
        for point in self.layout.values().flat_map(|pool| &pool.sites) {
            used.take(*point);
        }
        let mut cells: Vec<i32> = self.placement_ground.iter().copied().collect();
        cells.sort_unstable();
        let mut ground: Vec<Point> = cells
            .into_iter()
            .map(|cell| map.point(cell))
            .filter(|point| {
                polygon_contains(
                    &outline,
                    f64::from(point.x) / 1000.0,
                    f64::from(point.y) / 1000.0,
                ) && map.unique_surface(point.horizontal()) >= 0
                    && self.permits_spawn(map, *point)
                    && !world.in_safe_zone(&self.region, *point)
            })
            .collect();
        shuffle_ground(&mut ground, &self.revision);
        let found: Vec<Point> = ground
            .into_iter()
            .filter(|point| used.take(*point))
            .take(many)
            .collect();
        if found.len() < many {
            let total = area.indices.as_ref().map_or(0, Vec::len) + found.len();
            return Err(WorldEditError::invalid(format!(
                "This polygon has room for about {total} points with 2 m between them."
            )));
        }
        Ok(found)
    }

    fn editor_layout(&self) -> Value {
        let sites: Vec<Value> = self
            .layout
            .values()
            .flat_map(|pool| {
                pool.sites.iter().map(move |point| {
                    json!({
                        "species": pool.group.species,
                        "x": f64::from(point.x) / 1000.0,
                        "z": f64::from(point.y) / 1000.0,
                        "height": f64::from(point.height) / 1000.0,
                    })
                })
            })
            .collect();
        let mut settings = BTreeMap::new();
        let mut leash = BTreeMap::new();
        let mut maximum = BTreeMap::new();
        for pool in self.layout.values() {
            let group = &pool.group;
            settings.insert(
                group.species.clone(),
                MonsterSettings {
                    count: group.count,
                    aggro: group.aggro,
                    wander: group.wander,
                    respawn_seconds: group.respawn_seconds,
                },
            );
            leash.insert(group.species.clone(), group.leash);
            if self.single(&group.species) {
                maximum.insert(group.species.clone(), 1);
            }
        }
        json!({
            "revision": self.revision,
            "sites": sites,
            "areas": self.areas,
            "paint": self.territories,
            "settings": settings,
            "leash": leash,
            "maxCount": maximum,
            "nativeSpecies": self.native_species,
            "passiveSpecies": PASSIVE,
        })
    }

    fn seed_catalog(&mut self, groups: &[MonsterGroup]) {
        for group in groups {
            if self.defaults.contains_key(&group.species) || is_chest(&group.species) {
                continue;
            }
            let disabled = MonsterGroup {
                species: group.species.clone(),
                count: 0,
                wander: group.wander,
                aggro: group.aggro,
                leash: group.leash,
                respawn_seconds: group.respawn_seconds,
                center: None,
            };
            self.defaults.insert(group.species.clone(), group.clone());
            self.layout.insert(
                group.species.clone(),
                Pool {
                    group: disabled,
                    sites: Vec::new(),
                },
            );
            if group.count > 0 || PASSIVE.contains(&group.species.as_str()) {
                self.native_species.push(group.species.clone());
            }
        }
    }

    fn expand_catalog(&mut self, catalog: &[MonsterGroup]) {
        for group in catalog {
            if is_chest(&group.species) {
                self.chest_groups
                    .insert(group.species.clone(), group.clone());
                continue;
            }
            if self.defaults.contains_key(&group.species) {
                continue;
            }
            let disabled = MonsterGroup {
                species: group.species.clone(),
                count: 0,
                wander: group.wander,
                aggro: group.aggro,
                leash: group.leash,
                respawn_seconds: group.respawn_seconds,
                center: None,
            };
            self.defaults.insert(group.species.clone(), group.clone());
            self.layout.insert(
                group.species.clone(),
                Pool {
                    group: disabled,
                    sites: Vec::new(),
                },
            );
        }
    }

    fn enable_editor(
        &mut self,
        directory: &Path,
        map: &NavigationMap,
        _catalog: &MonsterCatalog,
    ) -> Result<(), WorldEditError> {
        let file = directory.join(format!("{}.json", self.region));
        self.override_file = Some(file.clone());
        if !file.exists() {
            return Ok(());
        }
        let previous = fs::read_to_string(&file)?;
        self.previous_file = Some(previous.clone());
        let mut draft: MonsterLayoutDraft = serde_json::from_str(&previous).map_err(|error| {
            WorldEditError::Io(std::io::Error::new(std::io::ErrorKind::InvalidData, error))
        })?;
        self.old_chests = take_chests(&mut draft);
        if let (Some(settings), Some(sites)) = (draft.settings.as_mut(), draft.sites.as_mut()) {
            for (species, base) in &self.defaults {
                if (self.native_species.contains(species) && base.count > 0)
                    || settings.contains_key(species)
                    || sites.contains_key(species)
                {
                    continue;
                }
                settings.insert(
                    species.clone(),
                    Some(MonsterSettings {
                        count: 0,
                        aggro: base.aggro,
                        wander: base.wander,
                        respawn_seconds: base.respawn_seconds,
                    }),
                );
                sites.insert(species.clone(), Some(Vec::new()));
            }
        }
        if let Some(sites) = draft.sites.as_mut() {
            let moved = settle(sites, draft.areas.as_deref(), map, |_, point| {
                self.permits_spawn(map, point)
            });
            if moved > 0 {
                println!(
                    "[world] {}: moved {moved} monster spots off blocked ground",
                    self.region
                );
            }
        }
        let validated = self.validate(&mut draft, map)?;
        self.install(&draft, validated);
        // Java spawns the authored population in its constructor, then an
        // editor layout replaces those actors. The fresh slots continue the
        // same public id sequence.
        self.next_id += self.slots.iter().filter(|slot| !slot.dormant).count() as i64;
        self.slots.clear();
        let changes = self.apply_pending(&HashSet::new());
        // No actors exist while loading, so there is nothing to remove.
        let _ = changes;
        Ok(())
    }

    fn validate(
        &self,
        draft: &mut MonsterLayoutDraft,
        map: &NavigationMap,
    ) -> Result<Validated, WorldEditError> {
        let names: Vec<String> = self.defaults.keys().cloned().collect();
        let name_set: HashSet<String> = names.iter().cloned().collect();
        let MonsterLayoutDraft {
            sites,
            paint,
            settings,
            areas,
            ..
        } = draft;
        let (Some(sites), Some(paint), Some(settings)) = (sites, paint, settings) else {
            return Err(WorldEditError::invalid("Invalid species list."));
        };
        if sites.keys().any(|key| !name_set.contains(key))
            || settings.len() != name_set.len()
            || settings.keys().any(|key| !name_set.contains(key))
            || paint.keys().any(|key| !name_set.contains(key))
        {
            return Err(WorldEditError::invalid("Invalid species list."));
        }
        let polygons =
            SpawnArea::validate(areas.as_deref(), &name_set).map_err(WorldEditError::invalid)?;
        let mut next = IndexMap::new();
        let mut used = Spacing::default();
        let mut territories: BTreeMap<String, Vec<Vec<f64>>> = BTreeMap::new();
        for name in &names {
            let base = self.defaults.get(name).expect("name came from defaults");
            let cfg = settings
                .get(name)
                .and_then(Option::as_ref)
                .ok_or_else(|| WorldEditError::invalid(format!("Invalid settings for {name}")))?;
            let mut empty = Vec::new();
            let coords: &mut Vec<Option<Vec<f64>>> = match sites.get_mut(name) {
                Some(Some(coords)) => coords,
                Some(None) => {
                    return Err(WorldEditError::invalid(format!(
                        "Invalid settings for {name}"
                    )));
                }
                None => &mut empty,
            };
            if cfg.count < 0
                || cfg.aggro < 0.0
                || cfg.aggro > base.leash
                || cfg.wander < 0.0
                || cfg.wander > base.leash
                || !(cfg.aggro + cfg.wander).is_finite()
                || cfg.respawn_seconds < 1
                || cfg.respawn_seconds > 86400
            {
                return Err(WorldEditError::invalid(format!(
                    "Invalid settings for {name}"
                )));
            }
            if PASSIVE.contains(&name.as_str()) && cfg.aggro != 0.0 {
                return Err(WorldEditError::invalid(format!(
                    "{name} only retaliates. Aggro must be zero."
                )));
            }
            if base.count == 1 && cfg.count > 1 {
                return Err(WorldEditError::invalid(format!(
                    "Only one {name} per encounter."
                )));
            }
            if coords.len() < cfg.count as usize {
                return Err(WorldEditError::invalid(format!(
                    "{name} needs a spawn point for each active monster."
                )));
            }
            let mut empty_paint = Vec::new();
            let mut paint_present = false;
            let circles: &mut Vec<Option<Vec<f64>>> = match paint.get_mut(name) {
                Some(Some(circles)) => {
                    paint_present = true;
                    circles
                }
                Some(None) => {
                    return Err(WorldEditError::invalid(
                        "Limit painting to 200 stamps per species.",
                    ));
                }
                None => &mut empty_paint,
            };
            if circles.len() > 200 {
                return Err(WorldEditError::invalid(
                    "Limit painting to 200 stamps per species.",
                ));
            }
            let mut clean_circles = Vec::with_capacity(circles.len());
            for circle in circles.iter() {
                let Some(circle) = circle else {
                    return Err(WorldEditError::invalid("Invalid brush."));
                };
                if circle.len() != 3
                    || !(circle[0] + circle[1] + circle[2]).is_finite()
                    || circle[0].abs() > 500.0
                    || circle[1].abs() > 500.0
                    || circle[2] < 1.0
                    || circle[2] > 30.0
                {
                    return Err(WorldEditError::invalid("Invalid brush."));
                }
                clean_circles.push(circle.clone());
            }
            let mut points = Vec::with_capacity(coords.len());
            for pair in coords.iter_mut() {
                let Some(pair) = pair else {
                    return Err(WorldEditError::invalid("Invalid coordinates."));
                };
                if pair.len() != 2
                    || !(pair[0] + pair[1]).is_finite()
                    || pair[0].abs() > 500.0
                    || pair[1].abs() > 500.0
                {
                    return Err(WorldEditError::invalid("Invalid coordinates."));
                }
                let cell = map.unique_surface(WorldPosition::new(
                    java_round(pair[0] * 1000.0) as i32,
                    java_round(pair[1] * 1000.0) as i32,
                ));
                if cell < 0 || !self.permits_spawn(map, map.point(cell)) {
                    return Err(WorldEditError::invalid(format!(
                        "{name} needs clear spawn ground."
                    )));
                }
                let point = map.point(cell);
                pair[0] = f64::from(point.x) / 1000.0;
                pair[1] = f64::from(point.y) / 1000.0;
                if !used.take(point) {
                    return Err(WorldEditError::invalid(format!(
                        "{name} needs more than 2 m spacing."
                    )));
                }
                points.push(point);
            }
            let split = SpawnArea::split(
                &polygons,
                name,
                &points,
                cfg.count,
                if base.count == 1 { 1 } else { i32::MAX },
            )
            .map_err(WorldEditError::invalid)?;
            if !clean_circles.is_empty() {
                for point in &split[0].points {
                    let x = f64::from(point.x) / 1000.0;
                    let y = f64::from(point.y) / 1000.0;
                    if !clean_circles
                        .iter()
                        .any(|circle| (x - circle[0]).hypot(y - circle[1]) <= circle[2])
                    {
                        return Err(WorldEditError::invalid(format!(
                            "{name} is outside its territory."
                        )));
                    }
                }
            }
            let group = MonsterGroup {
                species: name.clone(),
                count: cfg.count,
                wander: cfg.wander,
                aggro: cfg.aggro,
                leash: base.leash,
                respawn_seconds: cfg.respawn_seconds,
                center: base.center,
            };
            next.insert(
                name.clone(),
                Pool {
                    group,
                    sites: points,
                },
            );
            if paint_present {
                territories.insert(name.clone(), clean_circles.clone());
            }
        }
        Ok(Validated { next, territories })
    }

    fn install(&mut self, draft: &MonsterLayoutDraft, validated: Validated) {
        self.layout = validated.next;
        self.territories = validated.territories;
        let _ = draft;
        self.areas = draft
            .areas
            .as_ref()
            .map(|areas| {
                areas
                    .iter()
                    .filter_map(|area| area.clone())
                    .collect::<Vec<_>>()
            })
            .unwrap_or_default();
        self.allocate();
        self.revision = uuid_v4();
    }

    /// Hand the points of the monster and the chest layout to their polygons.
    fn allocate(&mut self) {
        let chests: Vec<Pool> = self
            .chests
            .pools
            .iter()
            .filter_map(|(species, pool)| {
                let mut group = self.chest_groups.get(species)?.clone();
                group.count = pool.count;
                group.respawn_seconds = pool.respawn_seconds;
                let sites = pool.sites.clone();
                Some(Pool { group, sites })
            })
            .collect();
        let monsters = self
            .layout
            .values()
            .map(|pool| (pool, self.areas.as_slice()));
        // Polygons only place the points of chests. Each tier may use them all.
        let chests = chests.iter().map(|pool| (pool, &[][..]));
        let mut allocations = Vec::new();
        for (pool, areas) in monsters.chain(chests) {
            let group = &pool.group;
            let parts = SpawnArea::split(areas, &group.species, &pool.sites, group.count, i32::MAX)
                .unwrap_or_default();
            for part in parts {
                if part.count == 0 {
                    continue;
                }
                let mut part_group = group.clone();
                part_group.count = part.count;
                allocations.push(Allocation {
                    id: part.id,
                    pool: Pool {
                        group: part_group,
                        sites: part.points,
                    },
                });
            }
        }
        self.pending = Some(allocations);
    }

    fn apply_pending(&mut self, targeted: &HashSet<i64>) -> LayoutChanges {
        let Some(allocations) = self.pending.take() else {
            return LayoutChanges::default();
        };
        let mut updated: Vec<Slot> = Vec::new();
        let mut removed: Vec<i64> = Vec::new();
        for allocation in allocations {
            let pool = allocation.pool;
            let group = pool.group;
            let all = Arc::new(pool.sites);
            let mut old: Vec<Slot> = self
                .slots
                .iter()
                .filter(|slot| slot.area_id == allocation.id && slot.species == group.species)
                .cloned()
                .collect();
            if old.len() > group.count as usize && group.species != "gloomfang" {
                old.sort_by_key(|slot| {
                    if !slot.alive {
                        2
                    } else if slot.id.is_some_and(|id| targeted.contains(&id)) {
                        0
                    } else {
                        1
                    }
                });
            }
            let packs = if group.species == "gloomfang" {
                (group.count + 3) / 4
            } else {
                1
            };
            let mut index = 0i32;
            for i in 0..packs {
                let n = (group.count - index).min(if packs == 1 { group.count } else { 4 });
                let extra = all.len() as i32 - group.count;
                let start = index + i * extra / packs;
                let end = index + n + (i + 1) * extra / packs;
                let den_sites = if packs == 1 {
                    all.clone()
                } else {
                    Arc::new(all[start as usize..end as usize].to_vec())
                };
                for _ in 0..n {
                    let brood = self.region == "dragon_lair"
                        && group.species.starts_with("black_dragon_brood_");
                    let mut slot = if (index as usize) < old.len() {
                        old[index as usize].clone()
                    } else {
                        Slot {
                            id: None,
                            species: group.species.clone(),
                            region: self.region.clone(),
                            area_id: allocation.id,
                            home: den_sites.first().copied().unwrap_or(Point::new(0, 0, 0)),
                            has_home: false,
                            sites: Arc::default(),
                            aggro: group.aggro,
                            leash: group.leash,
                            wander: group.wander,
                            respawn_ticks: u64::try_from(group.respawn_seconds)
                                .unwrap_or(0)
                                .saturating_mul(RESPAWN_TICK_SCALE),
                            alive: false,
                            dormant: brood,
                            due: if brood { u64::MAX } else { 0 },
                        }
                    };
                    // Match Java's order: assign the area, then invalidate a
                    // live home that no longer belongs to a polygon den.
                    slot.area_id = allocation.id;
                    if slot.area_id != 0 && slot.alive && !den_sites.contains(&slot.home) {
                        if let Some(id) = slot.id.take() {
                            removed.push(id);
                        }
                        slot.alive = false;
                        slot.due = 0;
                    }
                    slot.species = group.species.clone();
                    slot.sites = den_sites.clone();
                    slot.aggro = group.aggro;
                    slot.leash = group.leash;
                    slot.wander = group.wander;
                    slot.respawn_ticks = u64::try_from(group.respawn_seconds)
                        .unwrap_or(0)
                        .saturating_mul(RESPAWN_TICK_SCALE);
                    slot.dormant = brood && !slot.alive;
                    if slot.dormant {
                        slot.due = u64::MAX;
                    } else if !slot.alive && slot.due == u64::MAX {
                        slot.due = 0;
                    }
                    updated.push(slot);
                    index += 1;
                }
            }
        }
        let kept: HashSet<i64> = updated.iter().filter_map(|slot| slot.id).collect();
        for slot in &self.slots {
            if slot.alive
                && slot
                    .id
                    .is_some_and(|id| !kept.contains(&id) && !removed.contains(&id))
            {
                removed.push(slot.id.unwrap());
            }
        }
        self.slots = updated;
        let survivors = self
            .slots
            .iter()
            .filter(|slot| slot.alive)
            .filter_map(|slot| {
                slot.id.map(|id| SlotChange {
                    id,
                    home: slot.home,
                    aggro: slot.aggro,
                    leash: slot.leash,
                    wander: slot.wander,
                })
            })
            .collect();
        LayoutChanges { removed, survivors }
    }
}

/// Split the chests off a layout that was saved while they counted as monsters.
fn take_chests(draft: &mut MonsterLayoutDraft) -> Option<MonsterLayoutDraft> {
    fn split<T>(rows: &mut Option<IndexMap<String, T>>) -> Option<IndexMap<String, T>> {
        let (chests, rest) = rows.take()?.into_iter().partition(|(key, _)| is_chest(key));
        *rows = Some(rest);
        Some(chests)
    }
    let of_chest = |area: &Option<SpawnArea>| {
        area.as_ref()
            .and_then(|area| area.species.as_deref())
            .is_some_and(is_chest)
    };
    split(&mut draft.paint);
    let (areas, rest) = draft
        .areas
        .take()
        .unwrap_or_default()
        .into_iter()
        .partition(of_chest);
    draft.areas = Some(rest);
    let chests = MonsterLayoutDraft {
        sites: split(&mut draft.sites),
        settings: split(&mut draft.settings),
        areas: Some(areas),
        ..Default::default()
    };
    let placed = chests.sites.iter().flat_map(IndexMap::values).flatten();
    (placed.map(Vec::len).sum::<usize>() > 0).then_some(chests)
}

/// Safe zones and monster spawns never share ground.
fn safe_conflict<'a>(
    zones: &[SafeZone],
    pools: impl Iterator<Item = &'a Pool>,
    areas: impl Iterator<Item = &'a SpawnArea>,
) -> Option<String> {
    if zones.is_empty() {
        return None;
    }
    for area in areas {
        let Ok(outline) = area.shape() else { continue };
        if let Some(zone) = zones.iter().find(|zone| zone.overlaps(&outline)) {
            return Some(format!(
                "Safe zone {} overlaps monster area {} ({}).",
                zone.id,
                area.id,
                area.species.as_deref().unwrap_or("monster"),
            ));
        }
    }
    for pool in pools {
        for site in &pool.sites {
            let (x, z) = (f64::from(site.x) / 1000.0, f64::from(site.y) / 1000.0);
            if let Some(zone) = zones.iter().find(|zone| zone.contains(x, z)) {
                return Some(format!(
                    "Safe zone {} covers a {} spawn point at X {x:.1}, Z {z:.1}.",
                    zone.id, pool.group.species,
                ));
            }
        }
    }
    None
}

fn global_catalog(catalog: &MonsterCatalog) -> Vec<MonsterGroup> {
    let mut seen = HashSet::new();
    let mut result = Vec::new();
    for groups in catalog.groups().values() {
        for group in groups {
            if seen.insert(group.species.clone()) {
                result.push(group.clone());
            }
        }
    }
    result
}

fn build_region(
    region: &str,
    map: &NavigationMap,
    groups: &[MonsterGroup],
    catalog: &MonsterCatalog,
    directory: Option<&Path>,
) -> RegionPopulation {
    // A species can have different home chambers on different maps.
    let sites_for = |species: &str| {
        catalog
            .sites_for(&format!("{region}/{species}"))
            .or_else(|| catalog.sites_for(species))
    };
    let mut ordered = groups.to_vec();
    ordered.sort_by_key(|group| !(group.center.is_some() || sites_for(&group.species).is_some()));
    let mut ground = map.reachable_ground();
    ground.retain(|point| {
        !inside_bazaar(region, *point)
            && !within(*point, map.spawn(), 8.0)
            && map
                .services()
                .get(&108)
                .is_none_or(|service| !within(*point, *service, 6.0))
    });
    let placement_ground: HashSet<i32> =
        ground.iter().map(|point| map.surface(*point, 0)).collect();
    let ground_set: HashSet<Point> = ground.iter().copied().collect();
    shuffle_ground(&mut ground, region);
    let mut used: Vec<Point> = Vec::new();
    let mut defaults: IndexMap<String, MonsterGroup> = IndexMap::new();
    let mut layout: IndexMap<String, Pool> = IndexMap::new();
    let mut native_species = Vec::new();
    let territories: BTreeMap<String, Vec<Vec<f64>>> = BTreeMap::new();
    let mut slots = Vec::new();
    for group in ordered {
        if group.count == 0 && PASSIVE.contains(&group.species.as_str()) {
            native_species.push(group.species.clone());
            defaults.insert(group.species.clone(), group.clone());
            layout.insert(
                group.species.clone(),
                Pool {
                    group: MonsterGroup {
                        count: 0,
                        center: None,
                        ..group
                    },
                    sites: Vec::new(),
                },
            );
            continue;
        }
        assert!(
            group.count >= 1
                && group.wander > 0.0
                && group.respawn_seconds >= 1
                && group.aggro >= 0.0
                && group.leash >= group.wander,
            "Invalid group {:?}",
            group
        );
        let mut sites: Vec<Point> = Vec::new();
        if let Some(authored) = sites_for(&group.species) {
            for xz in authored {
                let requested = Point::new(
                    java_round(xz[0] * 1000.0) as i32,
                    java_round(xz[1] * 1000.0) as i32,
                    0,
                );
                let cell = map.unique_surface(requested.horizontal());
                if cell < 0
                    || !ground_set.contains(&map.point(cell))
                    || used
                        .iter()
                        .any(|other| within(map.point(cell), *other, 2.0))
                {
                    panic!(
                        "Invalid {} site {}",
                        group.species,
                        point_display(requested)
                    );
                }
                let point = map.point(cell);
                sites.push(point);
                used.push(point);
            }
        } else {
            let origin = if let Some(center) = group.center {
                Point::new(
                    (center[0] * 1000.0) as i32,
                    (center[2] * 1000.0) as i32,
                    (center[1] * 1000.0) as i32,
                )
            } else {
                ground
                    .iter()
                    .copied()
                    .find(|point| used.iter().all(|other| !within(*point, *other, 5.0)))
                    .expect("ground has an unused origin")
            };
            let radius = if group.count > 1 { 9.0 } else { 4.0 };
            let mut candidates: Vec<Point> = ground
                .iter()
                .copied()
                .filter(|point| within(*point, origin, radius))
                .collect();
            candidates.sort_by_key(|point| distance_squared(*point, origin));
            for point in candidates {
                if used.iter().any(|other| within(point, *other, 2.0)) {
                    continue;
                }
                sites.push(point);
                used.push(point);
                if sites.len() == (group.count * 2 + 1) as usize {
                    break;
                }
            }
        }
        if sites.len() <= group.count as usize {
            panic!("Insufficient sites {} {}", map.region(), group.species);
        }
        native_species.push(group.species.clone());
        let pool = Pool {
            group: group.clone(),
            sites: sites.clone(),
        };
        defaults.insert(group.species.clone(), group.clone());
        layout.insert(group.species.clone(), pool);
        if group.species == "gloomfang" {
            assert!(
                group.count % 4 == 0 && sites.len() == (group.count / 4 * 6) as usize,
                "Expected six sites per four hounds"
            );
            for chunk in sites.chunks_exact(6) {
                let den_sites = chunk.to_vec();
                for _ in 0..4 {
                    slots.push(new_slot(region, &group, 0, den_sites.clone()));
                }
            }
            continue;
        }
        for _ in 0..group.count {
            slots.push(new_slot(region, &group, 0, sites.clone()));
        }
    }
    RegionPopulation {
        region: region.to_string(),
        slots,
        respawned: 0,
        next_id: i64::from(regions::code(region)) * 1_000_000,
        awakened: false,
        rings: Vec::new(),
        chest_groups: IndexMap::new(),
        chests: ChestLayout::default(),
        old_chests: None,
        defaults,
        layout,
        native_species,
        territories,
        areas: Vec::new(),
        revision: uuid_v4(),
        placement_ground,
        pending: None,
        override_file: directory.map(|directory| directory.join(format!("{region}.json"))),
        previous_file: None,
    }
}

fn new_slot(region: &str, group: &MonsterGroup, area_id: i32, sites: Vec<Point>) -> Slot {
    let brood = region == "dragon_lair" && group.species.starts_with("black_dragon_brood_");
    Slot {
        id: None,
        species: group.species.clone(),
        region: region.to_string(),
        area_id,
        home: sites.first().copied().unwrap_or(Point::new(0, 0, 0)),
        has_home: false,
        sites: Arc::new(sites),
        aggro: group.aggro,
        leash: group.leash,
        wander: group.wander,
        respawn_ticks: u64::try_from(group.respawn_seconds)
            .unwrap_or(0)
            .saturating_mul(RESPAWN_TICK_SCALE),
        alive: false,
        dormant: brood,
        due: if brood { u64::MAX } else { 0 },
    }
}

fn inside_bazaar(region: &str, point: Point) -> bool {
    region == "desert" && point.x.abs() <= 52_250 && (-52_250..=55_250).contains(&point.y)
}

fn in_lair_chamber(point: Point) -> bool {
    point.y < 34_936
}

fn distance_squared(a: Point, b: Point) -> i64 {
    let dx = i64::from(a.x) - i64::from(b.x);
    let dy = i64::from(a.y) - i64::from(b.y);
    let dh = i64::from(a.height) - i64::from(b.height);
    dx * dx + dy * dy + dh * dh
}

fn within(a: Point, b: Point, metres: f64) -> bool {
    distance_squared(a, b) <= (metres * metres * 1e6) as i64
}

fn point_display(point: Point) -> String {
    format!(
        "Point[horizontal=WorldPosition[x={}, y={}], height={}]",
        point.x, point.y, point.height
    )
}

struct JavaRandom {
    seed: i64,
}

impl JavaRandom {
    fn new(seed: i32) -> Self {
        Self {
            seed: (i64::from(seed) ^ 0x5dee_ce66d) & ((1_i64 << 48) - 1),
        }
    }

    fn next(&mut self, bits: u32) -> i32 {
        self.seed = (self.seed.wrapping_mul(0x5dee_ce66d).wrapping_add(0xb)) & ((1_i64 << 48) - 1);
        (self.seed >> (48 - bits)) as i32
    }

    fn next_int(&mut self, bound: i32) -> i32 {
        debug_assert!(bound > 0);
        if (bound & (bound - 1)) == 0 {
            return (i64::from(bound) * i64::from(self.next(31)) >> 31) as i32;
        }
        loop {
            let bits = self.next(31);
            let value = bits % bound;
            if bits.wrapping_sub(value).wrapping_add(bound - 1) >= 0 {
                return value;
            }
        }
    }
}

fn shuffle_ground(ground: &mut [Point], region: &str) {
    let mut random = JavaRandom::new(java_hash(region));
    for index in (1..ground.len()).rev() {
        let swap = random.next_int((index + 1) as i32) as usize;
        ground.swap(index, swap);
    }
}

fn java_hash(text: &str) -> i32 {
    let mut hash: i32 = 0;
    for unit in text.encode_utf16() {
        hash = hash.wrapping_mul(31).wrapping_add(i32::from(unit));
    }
    hash
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
    use crate::content::monsters::MonsterCatalog;

    fn catalog(root: &Path) -> MonsterCatalog {
        MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap()
    }

    #[test]
    fn java_random_matches_the_spawn_shuffle() {
        assert_eq!(java_hash("island"), -1_179_387_371);
        let mut random = JavaRandom::new(java_hash("island"));
        assert_eq!(random.next_int(95_370), 64_893);
        assert_eq!(random.next_int(95_369), 20_425);
        assert_eq!(random.next_int(95_368), 4_820);
        assert_eq!(random.next_int(95_367), 82_823);
    }

    #[test]
    fn lair_brood_waits_for_the_dragon_and_does_not_respawn() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["dragon_lair"]).unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::new(&world, &monsters);
        assert_eq!(population.slots_for("dragon_lair"), 4);
        assert_eq!(population.due("dragon_lair", 0).len(), 1);
        assert_eq!(population.alive_for("dragon_lair"), 1);

        let (brood, due) = population.summon_brood(0);
        assert_eq!(brood.len(), 3);
        assert_eq!(due, None);
        assert!(
            brood
                .iter()
                .all(|spawn| spawn.species.starts_with("black_dragon_brood_"))
        );
        assert_eq!(population.alive_for("dragon_lair"), 4);

        let dismissed = population.dismiss_brood();
        assert_eq!(dismissed.len(), 3);
        assert_eq!(population.alive_for("dragon_lair"), 1);

        let (again, due) = population.summon_brood(10);
        assert_eq!(again.len(), 3);
        assert_eq!(due, None);
        let due = population.died(again[0].id, 20).unwrap();
        assert_eq!(due.1, u64::MAX);
        assert_eq!(population.alive_for("dragon_lair"), 3);
    }

    #[test]
    fn returning_creatures_and_the_hourly_limit_are_counted() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["wetlands"]).unwrap();
        let mut population = MonsterPopulation::new(&world, &catalog(&root));
        let first = population.due("wetlands", 0);
        assert_eq!(population.take_respawned(), [("wetlands".to_string(), 0)]);

        let normal = first.iter().filter(|spawn| drops_essence(&spawn.species));
        let (count, per_hour) = population.essence_capacity("wetlands");
        assert_eq!(count, normal.clone().count());
        assert!(count > 0 && per_hour > 0.0);
        assert_eq!(population.essence_capacity("town"), (0, 0.0));

        let id = normal.clone().next().unwrap().id;
        let (_, due) = population.died(id, 5).unwrap();
        population.due("wetlands", due);
        assert_eq!(population.take_respawned(), [("wetlands".to_string(), 1)]);
        assert_eq!(population.take_respawned(), [("wetlands".to_string(), 0)]);
    }

    #[test]
    fn summon_brood_does_not_spawn_other_due_monsters() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["dragon_lair"]).unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::new(&world, &monsters);
        assert_eq!(population.due("dragon_lair", 0).len(), 1);
        let region = population.regions.get_mut("dragon_lair").unwrap();
        let adult = region
            .slots
            .iter_mut()
            .find(|slot| slot.species == "black_dragon")
            .unwrap();
        adult.alive = false;
        adult.id = None;
        adult.dormant = false;
        adult.due = 0;
        let (spawns, due) = population.summon_brood(10);
        assert_eq!(spawns.len(), 3);
        assert!(
            spawns
                .iter()
                .all(|spawn| spawn.species.starts_with("black_dragon_brood_"))
        );
        assert_eq!(due, None);
        assert_eq!(population.alive_for("dragon_lair"), 3);
    }

    #[test]
    fn cave2_spawns_its_active_groups() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["cave2"]).unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::new(&world, &monsters);
        assert_eq!(population.slots_for("cave2"), 28);

        let spawns = population.due("cave2", 0);
        assert_eq!(spawns.len(), 28);
        assert_eq!(spawns.iter().filter(|s| s.species == "orivane").count(), 1);
        assert_eq!(population.alive_for("cave2"), 28);
        for species in ["cinderclasp", "gloamstalker", "veilbloom"] {
            assert_eq!(spawns.iter().filter(|s| s.species == species).count(), 9);
            assert!(crate::game::combat::monsters::get(species).is_some());
        }
    }

    #[test]
    fn wetlands_spawns_its_active_groups() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["wetlands"]).unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::new(&world, &monsters);
        assert_eq!(population.slots_for("wetlands"), 61);

        let spawns = population.due("wetlands", 0);
        assert_eq!(spawns.len(), 61);
        assert!(spawns.iter().any(|spawn| spawn.species == "ossivar"));
        let ossivar = spawns
            .iter()
            .find(|spawn| spawn.species == "ossivar")
            .unwrap();
        assert_eq!(ossivar.leash, 22.0);
        assert!(population.alive_for("wetlands") == 61);

        let due = population.died(ossivar.id, 10).unwrap();
        assert_eq!(due.0, "wetlands");
        assert_eq!(due.1, 10 + 90 * RESPAWN_TICK_SCALE);
        assert!(population.due("wetlands", 10).is_empty());
        let respawn = population.due("wetlands", due.1);
        assert_eq!(respawn.len(), 1);
        assert_eq!(respawn[0].species, "ossivar");
        assert_ne!(respawn[0].id, ossivar.id);
    }

    #[test]
    fn editor_files_keep_the_active_counts() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(
            &root.join("backend_v2/maps"),
            &["wetlands", "desert", "town", "island", "cave2"],
        )
        .unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::with_editor(
            &world,
            &monsters,
            &root.join("backend_v2/tests/world-edits"),
        )
        .unwrap();
        assert_eq!(population.slots_for("cave2"), 28);
        let cave = population.editor_layout("cave2").unwrap();
        let spawns = population.due("cave2", 0);
        for species in ["cinderclasp", "gloamstalker", "veilbloom"] {
            assert!(
                cave["nativeSpecies"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(|key| key == species)
            );
            assert_eq!(cave["settings"][species]["count"], 9);
            assert_eq!(spawns.iter().filter(|s| s.species == species).count(), 9);
        }
        assert_eq!(population.slots_for("wetlands"), 88);
        assert_eq!(population.slots_for("desert"), 41);
        assert_eq!(population.slots_for("town"), 0);
        assert_eq!(population.slots_for("island"), 0);
        let wetlands = population
            .editor_layout("wetlands")
            .expect("wetlands layout");
        assert_eq!(wetlands["settings"].as_object().unwrap().len(), 65);
        let spawns = population.due("wetlands", 0);
        assert_eq!(spawns.len(), 88);
        assert_eq!(spawns[0].id, 2_000_001);
        assert_eq!(population.due("desert", 0)[0].id, 5_000_001);
    }

    /// Clear ground on a map, more than 2 m apart.
    fn clear_ground(
        world: &World,
        monsters: &MonsterPopulation,
        region: &str,
        many: usize,
    ) -> Vec<[f64; 2]> {
        let map = world.map(region).unwrap();
        let mut spacing = Spacing::default();
        map.walkable_surfaces()
            .into_iter()
            .filter(|point| {
                monsters.permits_spawn(region, map, *point)
                    && map.unique_surface(point.horizontal()) >= 0
                    && spacing.take(*point)
            })
            .map(|point| [f64::from(point.x) / 1000.0, f64::from(point.y) / 1000.0])
            .take(many)
            .collect()
    }

    #[test]
    fn a_layer_holds_thousands_of_spawn_points() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["pines"]).unwrap();
        let edits = tempfile::tempdir().unwrap();
        let load =
            || MonsterPopulation::with_editor(&world, &catalog(&root), edits.path()).unwrap();
        let mut population = load();
        let ground = clear_ground(&world, &population, "pines", 3000);
        assert_eq!(ground.len(), 3000);

        let mut draft = population.editor_layout("pines").unwrap();
        draft["sites"] = json!({ "bee": ground });
        draft["settings"]["bee"]["count"] = json!(40);
        let draft = serde_json::from_value(draft).unwrap();
        population.save_layout(&world, "pines", draft).unwrap();

        let mut again = load();
        let sites = &again.editor_layout("pines").unwrap()["sites"];
        assert_eq!(sites.as_array().unwrap().len(), 3000);
        assert_eq!(again.due("pines", 0).len(), 40);
    }

    #[test]
    fn chests_are_placed_with_the_resources() {
        use crate::game::services::gathering::GatheringWorld;

        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["pines"]).unwrap();
        let edits = tempfile::tempdir().unwrap();
        let load = || {
            let mut population =
                MonsterPopulation::with_editor(&world, &catalog(&root), edits.path()).unwrap();
            let mut gathering = GatheringWorld::load(&root.join("data"), &world).unwrap();
            gathering
                .enable_editor(edits.path(), &world, &population)
                .unwrap();
            population.place_chests("pines", gathering.chests("pines"));
            population.apply_pending("pines", &HashSet::new());
            (population, gathering)
        };
        let (mut population, mut gathering) = load();
        let layout = population.editor_layout("pines").unwrap();
        assert!(layout["settings"].get("chest_t1").is_none());
        let spots = clear_ground(&world, &population, "pines", 6);

        let mut draft = gathering.editor_layout("pines").unwrap();
        assert_eq!(draft["settings"]["chest_t3"]["respawnSeconds"], 600);
        assert_eq!(draft["maxCount"]["chest_t6"], 128);
        draft["sites"] = json!({"wood": [spots[0]], "ore": []});
        draft["sites"]["chest"] = json!(spots[1..4]);
        draft["settings"]["chest_t3"] = json!({"count": 2, "respawnSeconds": 30});
        draft["settings"]["chest_t5"] = json!({"count": 2, "respawnSeconds": 30});
        // Three points cannot hold four chests.
        let crowded = serde_json::from_value(draft.clone()).unwrap();
        assert!(
            gathering
                .save_layout("pines", crowded, &world, &population)
                .is_err()
        );
        draft["settings"]["chest_t5"]["count"] = json!(1);
        let draft = serde_json::from_value(draft).unwrap();
        gathering
            .save_layout("pines", draft, &world, &population)
            .unwrap();
        population.place_chests("pines", gathering.chests("pines"));
        population.apply_pending("pines", &HashSet::new());
        let spawned = population.due("pines", 5);
        // Tiers share the points, and no two chests take the same one.
        let points: HashSet<Point> = spawned.iter().map(|spawn| spawn.point).collect();
        assert_eq!((spawned.len(), points.len()), (3, 3));
        assert_eq!(spawned[0].species, "chest_t3");
        assert_eq!(spawned[2].species, "chest_t5");
        assert_eq!(population.placements()["chest_t5"]["pines"], 3);
        assert!(!population.placements().contains_key("chest_t1"));
        let sites = &gathering.editor_layout("pines").unwrap()["sites"];
        assert_eq!(sites.as_array().unwrap().len(), 4);
        let (_, due) = population.died(spawned[0].id, 5).unwrap();
        assert_eq!(due, 5 + 30 * RESPAWN_TICK_SCALE);

        // Saving monsters leaves the chests alone, also after a restart.
        let mut draft = population.editor_layout("pines").unwrap();
        draft["sites"] = json!({ "bee": [spots[5]] });
        draft["settings"]["bee"]["count"] = json!(1);
        let draft = serde_json::from_value(draft).unwrap();
        population.save_layout(&world, "pines", draft).unwrap();
        assert!(
            population
                .apply_pending("pines", &HashSet::new())
                .removed
                .is_empty()
        );
        let (mut population, _) = load();
        let mut species: Vec<String> = population
            .due("pines", 0)
            .into_iter()
            .map(|spawn| spawn.species)
            .collect();
        species.sort();
        assert_eq!(species, ["bee", "chest_t3", "chest_t3", "chest_t5"]);
    }

    #[test]
    fn chests_from_an_old_monster_layout_move_to_the_resources() {
        use crate::game::services::gathering::GatheringWorld;

        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["pines"]).unwrap();
        let edits = tempfile::tempdir().unwrap();
        let monsters = catalog(&root);
        let file = edits.path().join("pines.json");
        let empty = MonsterPopulation::with_editor(&world, &monsters, edits.path()).unwrap();
        let spots = clear_ground(&world, &empty, "pines", 3);
        let mut old = empty.editor_layout("pines").unwrap();
        for species in CHESTS {
            old["settings"][species] = json!({"count": 0, "respawnSeconds": 600});
        }
        old["settings"]["chest_t2"]["count"] = json!(1);
        old["sites"] = json!({ "bee": [spots[0]], "chest_t2": spots[1..] });
        let [x, z] = spots[2];
        old["areas"] = json!([{"id": 1, "species": "chest_t2", "count": 1, "indices": [1],
            "vertices": [[x - 1.0, z - 1.0], [x + 1.0, z - 1.0], [x, z + 1.0]]}]);
        fs::write(&file, old.to_string()).unwrap();

        // The second start reads what the first one moved.
        for _ in 0..2 {
            let mut population =
                MonsterPopulation::with_editor(&world, &monsters, edits.path()).unwrap();
            let mut gathering = GatheringWorld::load(&root.join("data"), &world).unwrap();
            gathering
                .enable_editor(edits.path(), &world, &population)
                .unwrap();
            population.place_chests("pines", gathering.chests("pines"));
            population.apply_pending("pines", &HashSet::new());
            assert_eq!(population.due("pines", 0).len(), 2);
            let layout = population.editor_layout("pines").unwrap();
            assert_eq!(layout["sites"].as_array().unwrap().len(), 1);
            let resources = gathering.editor_layout("pines").unwrap();
            assert_eq!(resources["sites"].as_array().unwrap().len(), 2);
            assert_eq!(resources["areas"][0]["species"], "chest");
            assert_eq!(resources["areas"][0]["indices"], json!([1]));
            assert_eq!(resources["settings"]["chest_t2"]["count"], 2);
        }
    }

    #[test]
    fn monsters_skip_spawn_points_beside_a_teleport() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["pines"]).unwrap();
        let edits = tempfile::tempdir().unwrap();
        let mut population =
            MonsterPopulation::with_editor(&world, &catalog(&root), edits.path()).unwrap();
        let ground = clear_ground(&world, &population, "pines", 2000);
        let (gate, far) = (ground[0], ground[1999]);
        let mut draft = population.editor_layout("pines").unwrap();
        draft["sites"] = json!({ "bee": [gate, far] });
        draft["settings"]["bee"]["count"] = json!(2);
        let draft = serde_json::from_value(draft).unwrap();
        population.save_layout(&world, "pines", draft).unwrap();
        population.apply_pending("pines", &HashSet::new());
        population.set_rings("pines", vec![gate]);
        let spawned = population.due("pines", 0);
        assert_eq!(spawned.len(), 1);
        assert_eq!(f64::from(spawned[0].point.x) / 1000.0, far[0]);
        // The point works again once the teleport is gone.
        population.set_rings("pines", Vec::new());
        assert_eq!(population.due("pines", 1000).len(), 1);
    }

    #[test]
    fn a_map_holds_any_number_of_living_monsters() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["pines"]).unwrap();
        let edits = tempfile::tempdir().unwrap();
        let mut population =
            MonsterPopulation::with_editor(&world, &catalog(&root), edits.path()).unwrap();
        let ground = clear_ground(&world, &population, "pines", 3000);
        let mut draft = population.editor_layout("pines").unwrap();
        assert!(draft["maxCount"].get("bee").is_none());
        draft["sites"] = json!({ "bee": ground });
        draft["settings"]["bee"]["count"] = json!(3000);
        let draft = serde_json::from_value(draft).unwrap();
        population.save_layout(&world, "pines", draft).unwrap();
        population.apply_pending("pines", &HashSet::new());
        let spawned = population.due("pines", 0);
        assert_eq!(spawned.len(), 3000);
        let homes: HashSet<Point> = spawned.iter().map(|spawn| spawn.point).collect();
        assert_eq!(homes.len(), 3000);
    }

    #[test]
    fn polygons_take_new_numbers_from_the_monsters_page() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("backend_v2/maps"), &["pines"]).unwrap();
        let edits = tempfile::tempdir().unwrap();
        let mut population =
            MonsterPopulation::with_editor(&world, &catalog(&root), edits.path()).unwrap();
        let ground = clear_ground(&world, &population, "pines", 3000);
        let half = |west: bool| -> Vec<[f64; 2]> {
            let side = ground.iter().filter(|p| (p[0] < 0.0) == west);
            side.take(10).copied().collect()
        };
        let sites: Vec<[f64; 2]> = [half(true), half(false), vec![ground[2999]]].concat();
        let mut draft = population.editor_layout("pines").unwrap();
        draft["sites"] = json!({ "bee": sites });
        draft["settings"]["bee"]["count"] = json!(1);
        draft["areas"] = json!([
            {"id": 1, "species": "bee", "count": 4, "indices": (0..10).collect::<Vec<i32>>(),
             "vertices": [[-200.0, -200.0], [-0.1, -200.0], [-0.1, 200.0], [-200.0, 200.0]]},
            {"id": 2, "species": "bee", "count": 5, "indices": (10..20).collect::<Vec<i32>>(),
             "vertices": [[-0.05, -200.0], [200.0, -200.0], [200.0, 200.0], [-0.05, 200.0]]},
        ]);
        let draft = serde_json::from_value(draft).unwrap();
        population.save_layout(&world, "pines", draft).unwrap();

        let mut set = |area: i32, points: usize, count: i32| {
            let change = SpawnChange {
                region: "pines".into(),
                revision: population.spawn_summary()["pines"]["revision"]
                    .as_str()
                    .unwrap()
                    .into(),
                species: "bee".into(),
                area,
                points,
                count,
            };
            let draft = population.resized(&world, &change)?;
            population.save_layout(&world, "pines", draft)?;
            Ok::<Value, WorldEditError>(
                population.spawn_summary()["pines"]["species"]["bee"]["areas"].clone(),
            )
        };
        // Fewer points in the first polygon must not mix up the second one.
        let row = |id: i32, points: usize, count: i32| json!({"id": id, "points": points, "count": count});
        assert_eq!(
            set(1, 3, 2).unwrap(),
            json!([row(1, 3, 2), row(2, 10, 5), row(0, 1, 1)])
        );
        assert_eq!(
            set(2, 60, 55).unwrap(),
            json!([row(1, 3, 2), row(2, 60, 55), row(0, 1, 1)])
        );
        assert_eq!(
            set(0, 1, 0).unwrap(),
            json!([row(1, 3, 2), row(2, 60, 55), row(0, 1, 0)])
        );
        assert!(set(0, 5, 1).is_err());
        assert!(set(1, 3, 4).is_err());
        assert!(set(2, 1_000_000, 4).is_err());
        assert!(set(9, 3, 1).is_err());
    }
}
