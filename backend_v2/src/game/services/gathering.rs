//! Resource node pools driven by the gathering packet and the five tick clock.
//!
//! Node handles identify one life of a resource, never a fixed site. The
//! resource layout of the map editor also holds the treasure chests. Those are
//! checked and saved here, but the monster population spawns them.

use std::collections::{BTreeMap, HashSet};
use std::fs;
use std::io::ErrorKind;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, bail};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

use crate::content::regions;
use crate::game::models::nav::Point;
use crate::game::models::position::{WorldPosition, java_round};
use crate::game::models::spawn_area::{SiteList, Spacing, SpawnArea, settle};
use crate::game::models::world_edit::WorldEditError;
use crate::game::services::population::{
    self, CHESTS, ChestLayout, ChestPool, MonsterLayoutDraft, MonsterPopulation,
};
use crate::game::services::world::World;
use crate::ids::uuid_v4;
use crate::sim::state::Sim;

const TICKS_PER_SECOND: i64 = 100;
const SERIAL_START: i64 = 10_000_000;

pub const HEALTH_DEFAULT: i32 = 10;
pub const REACH: f64 = 1.85;
pub const MAX_REACH: f64 = 45.0;
pub const KINDS: [&str; 2] = ["wood", "ore"];
/// Spawn points of the treasure chests. All tiers share them, and each tier has
/// its own count and cooldown for the whole map.
const CHEST: &str = "chest";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Settings {
    pub count: usize,
    #[serde(rename = "respawnSeconds")]
    pub respawn_seconds: i64,
}

/// Editor settings use Java's signed fields so negative values reach the
/// same validation messages instead of being rejected while parsing.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GatheringSettingsDraft {
    #[serde(default)]
    pub count: i32,
    #[serde(default, rename = "respawnSeconds")]
    pub respawn_seconds: i32,
}

/// Java `Gathering.Layout`.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct GatheringLayoutDraft {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub revision: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sites: Option<IndexMap<String, Option<Vec<Option<Vec<f64>>>>>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub settings: Option<IndexMap<String, Option<GatheringSettingsDraft>>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub areas: Option<Vec<Option<SpawnArea>>>,
}

#[derive(Debug, Clone)]
struct Allocation {
    kind: String,
    id: i32,
    pool: Pool,
}

#[derive(Debug, Clone)]
pub struct Pool {
    pub sites: Vec<Point>,
    pub settings: Settings,
}

impl Pool {
    fn new(sites: Vec<Point>, settings: Settings) -> Self {
        Self { sites, settings }
    }
}

#[derive(Debug, Clone)]
pub struct Node {
    pub kind: String,
    pub sites: Vec<Point>,
    pub cooldown: i64,
    pub site: i32,
    pub id: i64,
    pub hp: i32,
    pub worker: i64,
    pub area_id: i32,
    pub due: i64,
    pub start: i64,
    pub contact: i64,
    pub next: i64,
    pub tool: i64,
}

impl Node {
    fn new(kind: &str, sites: Vec<Point>, cooldown: i64) -> Self {
        Self {
            kind: kind.to_string(),
            sites,
            cooldown,
            site: -1,
            id: 0,
            hp: 0,
            worker: 0,
            area_id: 0,
            due: 0,
            start: 0,
            contact: 0,
            next: 0,
            tool: 0,
        }
    }

    pub fn point(&self) -> Option<Point> {
        let site = usize::try_from(self.site).ok()?;
        self.sites.get(site).copied()
    }

    fn release(&mut self) {
        self.worker = 0;
        self.start = 0;
        self.contact = 0;
        self.tool = 0;
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct GatheringState {
    pub id: i64,
    pub kind: String,
    pub site: i32,
    pub hp: i32,
    pub worker: i64,
    pub start: i64,
    pub contact: i64,
    pub coords: [i32; 3],
}

#[derive(Debug)]
struct RegionGathering {
    region: String,
    layout: IndexMap<String, Pool>,
    chests: IndexMap<String, Pool>,
    nodes: Vec<Node>,
    health: i32,
    original_sites: HashSet<Point>,
    random: Random,
    areas: Vec<SpawnArea>,
    revision: String,
    pending: Option<Vec<Allocation>>,
    file: Option<PathBuf>,
    previous_file: Option<String>,
}

#[derive(Debug)]
pub struct GatheringWorld {
    regions: IndexMap<String, RegionGathering>,
    serial: i64,
    respawned: Vec<(String, String)>,
}

impl Default for GatheringWorld {
    fn default() -> Self {
        Self {
            regions: IndexMap::new(),
            serial: SERIAL_START,
            respawned: Vec::new(),
        }
    }
}

#[derive(Debug, Deserialize)]
struct ConfigFile {
    #[serde(default)]
    active_per_kind: usize,
    #[serde(default)]
    respawn_seconds: i64,
    #[serde(default)]
    health: i32,
    #[serde(default)]
    regions: BTreeMap<String, BTreeMap<String, Vec<[i32; 3]>>>,
}

struct Config {
    active_per_kind: usize,
    respawn_seconds: i64,
    health: i32,
    regions: BTreeMap<String, BTreeMap<String, Vec<[i32; 3]>>>,
}

impl Config {
    fn load(data_dir: &Path) -> Result<Self> {
        let path = data_dir.join("gathering.json");
        let text = match std::fs::read_to_string(&path) {
            Ok(text) => text,
            Err(error) if error.kind() == ErrorKind::NotFound => {
                bail!("missing gathering configuration at {}", path.display())
            }
            Err(error) => {
                return Err(error).with_context(|| format!("reading {}", path.display()));
            }
        };
        let config: ConfigFile =
            serde_json::from_str(&text).with_context(|| format!("parsing {}", path.display()))?;
        Ok(Self {
            active_per_kind: config.active_per_kind,
            respawn_seconds: config.respawn_seconds,
            health: config.health,
            regions: config.regions,
        })
    }
}

impl RegionGathering {
    fn new(region: &str, config: &Config, world: &World) -> Result<Self> {
        let map = world
            .map(region)
            .with_context(|| format!("missing navigation map for {region}"))?;
        let rows = config.regions.get(region);
        let configured = rows.is_some();
        let mut layout = IndexMap::new();
        let mut nodes = Vec::new();
        let mut original_sites = HashSet::new();
        for kind in KINDS {
            let mut sites = Vec::new();
            if let Some(rows) = rows.and_then(|rows| rows.get(kind)) {
                for row in rows {
                    let point = Point::new(row[0], row[2], row[1]);
                    if map.surface(point, 0) < 0 || !original_sites.insert(point) {
                        bail!("Invalid {region} {kind} site {point:?}");
                    }
                    sites.push(point);
                }
            }
            let count = if configured {
                config.active_per_kind
            } else {
                0
            };
            if count > sites.len() {
                bail!("Need enough sites for {kind}");
            }
            let cooldown = config.respawn_seconds * TICKS_PER_SECOND;
            layout.insert(
                kind.to_string(),
                Pool::new(
                    sites.clone(),
                    Settings {
                        count,
                        respawn_seconds: config.respawn_seconds,
                    },
                ),
            );
            for _ in 0..count {
                nodes.push(Node::new(kind, sites.clone(), cooldown));
            }
        }
        Ok(Self {
            region: region.to_string(),
            layout,
            chests: IndexMap::new(),
            nodes,
            health: config.health,
            original_sites,
            random: Random::new(region),
            areas: Vec::new(),
            revision: uuid_v4(),
            pending: None,
            file: None,
            previous_file: None,
        })
    }

    fn apply_layout(&mut self) {
        let Some(next) = self.pending.take() else {
            return;
        };
        let mut updated: Vec<Node> = Vec::new();
        for allocation in next {
            let kind = allocation.kind;
            let pool = allocation.pool;
            let count = pool.settings.count;
            let mut old: Vec<Node> = self
                .nodes
                .iter()
                .filter(|node| node.kind == kind && node.area_id == allocation.id)
                .cloned()
                .collect();
            old.sort_by_key(|node| {
                if node.worker != 0 {
                    0
                } else if node.hp > 0 {
                    1
                } else {
                    2
                }
            });
            let mut left = count;
            for mut node in old {
                let index = node
                    .point()
                    .and_then(|point| pool.sites.iter().position(|site| *site == point))
                    .map_or(-1, |index| index as i32);
                if left == 0 || (index < 0 && node.hp > 0) {
                    node.release();
                    node.hp = 0;
                    continue;
                }
                node.site = index;
                node.sites = pool.sites.clone();
                node.cooldown = pool.settings.respawn_seconds * TICKS_PER_SECOND;
                updated.push(node);
                left -= 1;
            }
            for _ in 0..left {
                let mut node = Node::new(
                    &kind,
                    pool.sites.clone(),
                    pool.settings.respawn_seconds * TICKS_PER_SECOND,
                );
                node.area_id = allocation.id;
                updated.push(node);
            }
        }
        let kept: HashSet<i64> = updated
            .iter()
            .filter(|node| node.id != 0)
            .map(|node| node.id)
            .collect();
        for node in &mut self.nodes {
            if node.id != 0 && !kept.contains(&node.id) {
                node.release();
                node.hp = 0;
            }
        }
        self.nodes = updated;
    }

    /// Take over checked pools: resources grow here, chests spawn elsewhere.
    fn keep(&mut self, pools: IndexMap<String, Pool>) {
        (self.chests, self.layout) = pools
            .into_iter()
            .partition(|(kind, _)| population::is_chest(kind));
    }

    /// The resources in use, the way the editor sends them.
    fn saved_draft(&self) -> GatheringLayoutDraft {
        let metres = |value: i32| f64::from(value) / 1000.0;
        let mut draft = GatheringLayoutDraft::default();
        for (kind, pool) in &self.layout {
            let sites = pool.sites.iter();
            draft.sites.get_or_insert_default().insert(
                kind.clone(),
                Some(
                    sites
                        .map(|p| Some(vec![metres(p.x), metres(p.y)]))
                        .collect(),
                ),
            );
            draft.settings.get_or_insert_default().insert(
                kind.clone(),
                Some(GatheringSettingsDraft {
                    count: pool.settings.count as i32,
                    respawn_seconds: pool.settings.respawn_seconds as i32,
                }),
            );
        }
        draft
    }

    fn install(&mut self, draft: &GatheringLayoutDraft) {
        self.areas = draft
            .areas
            .as_ref()
            .map(|areas| areas.iter().filter_map(|area| area.clone()).collect())
            .unwrap_or_default();
        let mut allocations = Vec::new();
        for (kind, pool) in &self.layout {
            let parts = SpawnArea::split(
                &self.areas,
                kind,
                &pool.sites,
                pool.settings.count as i32,
                128,
            )
            .unwrap_or_default();
            for part in parts {
                allocations.push(Allocation {
                    kind: kind.clone(),
                    id: part.id,
                    pool: Pool {
                        sites: part.points,
                        settings: Settings {
                            count: part.count as usize,
                            respawn_seconds: pool.settings.respawn_seconds,
                        },
                    },
                });
            }
        }
        self.pending = Some(allocations);
    }

    fn validate(
        &self,
        draft: &GatheringLayoutDraft,
        world: &World,
        terrain: &MonsterPopulation,
    ) -> Result<IndexMap<String, Pool>, WorldEditError> {
        let (Some(sites), Some(settings)) = (&draft.sites, &draft.settings) else {
            return Err(WorldEditError::invalid("Expected wood, ore and chests."));
        };
        let names = HashSet::from([KINDS[0], KINDS[1], CHEST].map(String::from));
        if sites.keys().any(|key| !names.contains(key))
            || settings
                .keys()
                .any(|key| !KINDS.iter().chain(&CHESTS).any(|kind| kind == key))
        {
            return Err(WorldEditError::invalid("Expected wood, ore and chests."));
        }
        let map = world
            .map(&self.region)
            .ok_or_else(|| WorldEditError::invalid(format!("Unknown map: {}", self.region)))?;
        let polygons =
            SpawnArea::validate(draft.areas.as_deref(), &names).map_err(WorldEditError::invalid)?;
        let mut used = Spacing::default();
        let mut next = IndexMap::new();
        let checked = |kind: &str| {
            settings
                .get(kind)
                .and_then(Option::as_ref)
                .filter(|cfg| {
                    (0..=128).contains(&cfg.count) && (1..=86400).contains(&cfg.respawn_seconds)
                })
                .ok_or_else(|| WorldEditError::invalid(format!("Invalid {kind} settings.")))
        };
        let mut tiers = Vec::new();
        for kind in CHESTS {
            // Files from before chests moved here do not name them.
            tiers.push(if settings.contains_key(kind) {
                checked(kind)?.clone()
            } else {
                GatheringSettingsDraft {
                    count: 0,
                    respawn_seconds: terrain.chest_respawn(&self.region, kind),
                }
            });
        }
        let no_chests = Some(Vec::new());
        for kind in [KINDS[0], KINDS[1], CHEST] {
            let chest = kind == CHEST;
            let coords = sites
                .get(kind)
                .or(chest.then_some(&no_chests))
                .and_then(Option::as_ref)
                .ok_or_else(|| WorldEditError::invalid(format!("Invalid {kind} settings.")))?;
            let active: i32 = if chest {
                tiers.iter().map(|tier| tier.count).sum()
            } else {
                checked(kind)?.count
            };
            if coords.len() < active as usize {
                return Err(WorldEditError::invalid(format!(
                    "{kind} needs a spawn point for each active {}.",
                    if chest {
                        "chest of any tier"
                    } else {
                        "resource"
                    }
                )));
            }
            let mut points = Vec::with_capacity(coords.len());
            for pair in coords {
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
                let point = if cell >= 0 {
                    map.point(cell)
                } else {
                    Point::new(0, 0, 0)
                };
                if cell < 0
                    || (!terrain.permits_spawn(&self.region, map, point)
                        && (chest || !self.original_sites.contains(&point)))
                {
                    return Err(WorldEditError::invalid("Choose clear resource ground."));
                }
                if !used.take(point) {
                    return Err(WorldEditError::invalid("Keep resources over 2 m apart."));
                }
                points.push(point);
            }
            SpawnArea::split(
                &polygons,
                kind,
                &points,
                if chest { 0 } else { active },
                128,
            )
            .map_err(WorldEditError::invalid)?;
            if chest {
                for (tier, cfg) in CHESTS.iter().zip(&tiers) {
                    let settings = Settings {
                        count: cfg.count as usize,
                        respawn_seconds: cfg.respawn_seconds.into(),
                    };
                    next.insert(tier.to_string(), Pool::new(points.clone(), settings));
                }
                continue;
            }
            let cfg = checked(kind)?;
            next.insert(
                kind.to_string(),
                Pool {
                    sites: points,
                    settings: Settings {
                        count: cfg.count as usize,
                        respawn_seconds: i64::from(cfg.respawn_seconds),
                    },
                },
            );
        }
        Ok(next)
    }

    /// Spawn points by kind. The chest tiers share one list.
    fn site_lists(&self) -> impl Iterator<Item = (&str, &Vec<Point>)> {
        let resources = self.layout.iter().map(|(kind, pool)| (kind.as_str(), pool));
        let chests = self.chests.values().take(1).map(|pool| (CHEST, pool));
        resources
            .chain(chests)
            .map(|(kind, pool)| (kind, &pool.sites))
    }

    fn editor_layout(&self) -> Value {
        let mut settings = IndexMap::new();
        let mut sites = Vec::new();
        let mut maximum = IndexMap::new();
        for (kind, points) in self.site_lists() {
            for point in points {
                sites.push(json!({
                    "species": kind,
                    "x": f64::from(point.x) / 1000.0,
                    "z": f64::from(point.y) / 1000.0,
                    "height": f64::from(point.height) / 1000.0,
                }));
            }
        }
        for (kind, pool) in self.layout.iter().chain(&self.chests) {
            maximum.insert(kind.clone(), 128);
            settings.insert(
                kind.clone(),
                GatheringSettingsDraft {
                    count: pool.settings.count as i32,
                    respawn_seconds: pool.settings.respawn_seconds as i32,
                },
            );
        }
        json!({
            "revision": self.revision,
            "sites": sites,
            "areas": self.areas,
            "settings": settings,
            "paint": {},
            "maxCount": maximum,
        })
    }

    fn enable_editor(
        &mut self,
        directory: &Path,
        world: &World,
        terrain: &MonsterPopulation,
    ) -> Result<bool, WorldEditError> {
        let file = directory.join(format!("{}-resources.json", self.region));
        self.file = Some(file.clone());
        let mut draft = self.saved_draft();
        if file.exists() {
            let previous = fs::read_to_string(&file)?;
            let parsed: Option<GatheringLayoutDraft> =
                serde_json::from_str(&previous).map_err(|error| {
                    WorldEditError::Io(std::io::Error::new(std::io::ErrorKind::InvalidData, error))
                })?;
            draft = parsed.unwrap_or_default();
            self.previous_file = Some(previous);
        }
        share_chests(&mut draft);
        if let (Some(sites), Some(map)) = (draft.sites.as_mut(), world.map(&self.region)) {
            let moved = settle(sites, draft.areas.as_deref(), map, |kind, point| {
                terrain.permits_spawn(&self.region, map, point)
                    || (kind != CHEST && self.original_sites.contains(&point))
            });
            if moved > 0 {
                println!(
                    "[world] {}: moved {moved} resource spots off blocked ground",
                    self.region
                );
            }
        }
        if let Some(old) = terrain.old_chests(&self.region)
            && let Some(mut merged) = with_chests(&draft, old)
        {
            share_chests(&mut merged);
            match self.validate(&merged, world, terrain) {
                Ok(_) => {
                    self.previous_file = Some(write_layout(&file, &merged)?);
                    draft = merged;
                }
                Err(error) => eprintln!(
                    "[world] {}: chests stay out of the resource layout: {error:?}",
                    self.region
                ),
            }
        }
        let next = self.validate(&draft, world, terrain)?;
        self.keep(next);
        if self.previous_file.is_none() {
            return Ok(false);
        }
        self.nodes.clear();
        self.install(&draft);
        Ok(true)
    }

    fn save_layout(
        &mut self,
        mut draft: GatheringLayoutDraft,
        world: &World,
        terrain: &MonsterPopulation,
    ) -> Result<Value, WorldEditError> {
        share_chests(&mut draft);
        if draft.revision.as_deref() != Some(self.revision.as_str()) {
            return Err(WorldEditError::invalid(
                "Resources changed. Reload before saving.",
            ));
        }
        let next = self.validate(&draft, world, terrain)?;
        let Some(file) = self.file.as_ref() else {
            return Err(WorldEditError::Io(std::io::Error::new(
                std::io::ErrorKind::NotFound,
                "no resource file configured",
            )));
        };
        if let Some(parent) = file.parent() {
            fs::create_dir_all(parent)?;
        }
        let current = if file.exists() {
            Some(fs::read_to_string(file)?)
        } else {
            None
        };
        if self.previous_file != current {
            return Err(WorldEditError::invalid(
                "Resource file changed externally. Restart and reload.",
            ));
        }
        self.previous_file = Some(write_layout(file, &draft)?);
        self.keep(next);
        self.install(&draft);
        self.revision = uuid_v4();
        Ok(self.editor_layout())
    }

    /// Refill due nodes. Returns the kind of each one that came back.
    fn respawn(&mut self, now: i64, serial: &mut i64) -> Vec<String> {
        self.apply_layout();
        let mut returned = Vec::new();
        for index in 0..self.nodes.len() {
            let (hp, due, kind, area_id, site, site_count) = {
                let node = &self.nodes[index];
                (
                    node.hp,
                    node.due,
                    node.kind.clone(),
                    node.area_id,
                    node.site,
                    node.sites.len(),
                )
            };
            if hp != 0 || due > now {
                continue;
            }
            let mut free: Vec<usize> = (0..site_count).collect();
            for other in self.nodes.iter() {
                if other.hp > 0 && other.area_id == area_id && other.kind == kind {
                    if let Ok(occupied) = usize::try_from(other.site) {
                        free.retain(|candidate| *candidate != occupied);
                    }
                }
            }
            if free.is_empty() {
                continue;
            }
            if free.len() > 1 {
                if let Ok(previous) = usize::try_from(site) {
                    free.retain(|candidate| *candidate != previous);
                }
            }
            let choice = self.random.range(free.len());
            let node = &mut self.nodes[index];
            node.site = free[choice] as i32;
            *serial = serial.saturating_add(1);
            if node.id != 0 {
                returned.push(node.kind.clone());
            }
            node.id = *serial;
            node.hp = self.health;
        }
        returned
    }

    fn snapshot(&self) -> Vec<GatheringState> {
        self.nodes
            .iter()
            .filter(|node| node.hp > 0)
            .filter_map(|node| {
                let point = node.point()?;
                Some(GatheringState {
                    id: node.id,
                    kind: node.kind.clone(),
                    site: node.site,
                    hp: node.hp,
                    worker: node.worker,
                    start: node.start,
                    contact: node.contact,
                    coords: [point.x, point.height, point.y],
                })
            })
            .collect()
    }
}

/// Give all chest tiers the same spawn points. Layouts saved before had a list
/// and polygons for each tier; their active counts now apply to the whole map.
fn share_chests(draft: &mut GatheringLayoutDraft) {
    let Some(sites) = draft.sites.as_mut() else {
        return;
    };
    let mut shared: Vec<Option<Vec<f64>>> = sites.get(CHEST).cloned().flatten().unwrap_or_default();
    let (rest, lists): (SiteList, SiteList) = std::mem::take(sites)
        .into_iter()
        .partition(|(kind, _)| !population::is_chest(kind));
    *sites = rest;
    let mut old_areas: Vec<&mut SpawnArea> = Vec::new();
    for area in draft.areas.iter_mut().flatten().flatten() {
        match area.species.as_deref() {
            Some(CHEST) => area.count = 0,
            Some(species) if population::is_chest(species) => old_areas.push(area),
            _ => {}
        }
    }
    for (kind, spots) in lists {
        let first = shared.len() as i32;
        shared.extend(spots.into_iter().flatten());
        for area in &mut old_areas {
            if area.species.as_deref() != Some(kind.as_str()) {
                continue;
            }
            for index in area.indices.iter_mut().flatten() {
                *index = index.saturating_add(first);
            }
            if let Some(Some(tier)) = draft.settings.as_mut().and_then(|all| all.get_mut(&kind)) {
                tier.count = tier.count.saturating_add(area.count);
            }
            area.species = Some(CHEST.to_string());
            area.count = 0;
        }
    }
    sites.insert(CHEST.to_string(), Some(shared));
}

/// Add the chests of an old monster layout, unless this layout has its own.
fn with_chests(
    draft: &GatheringLayoutDraft,
    old: &MonsterLayoutDraft,
) -> Option<GatheringLayoutDraft> {
    let mut merged = draft.clone();
    let settings = merged.settings.as_mut()?;
    if settings.keys().any(|kind| population::is_chest(kind)) {
        return None;
    }
    for (kind, group) in old.settings.iter().flatten() {
        let group = group.as_ref().map(|group| GatheringSettingsDraft {
            count: group.count,
            respawn_seconds: group.respawn_seconds,
        });
        settings.insert(kind.clone(), group);
    }
    let sites = merged.sites.as_mut()?;
    for kind in old.settings.iter().flat_map(IndexMap::keys) {
        let points = old.sites.as_ref().and_then(|sites| sites.get(kind));
        sites.insert(kind.clone(), points.cloned().flatten().or(Some(Vec::new())));
    }
    let areas = merged.areas.get_or_insert_default();
    let mut id = areas
        .iter()
        .flatten()
        .map(|area| area.id)
        .max()
        .unwrap_or(0);
    for area in old.areas.iter().flatten().flatten() {
        id += 1;
        areas.push(Some(SpawnArea { id, ..area.clone() }));
    }
    Some(merged)
}

/// Replace a layout file in one step. Returns what it holds now.
fn write_layout(file: &Path, draft: &GatheringLayoutDraft) -> Result<String, WorldEditError> {
    let json = serde_json::to_string(draft).map_err(|error| {
        WorldEditError::Io(std::io::Error::new(std::io::ErrorKind::InvalidData, error))
    })?;
    let parent = file
        .parent()
        .ok_or_else(|| WorldEditError::Io(std::io::Error::other("no resource parent")))?;
    let temp = parent.join(format!("resources-{}.tmp", uuid_v4()));
    fs::write(&temp, &json)?;
    let result = fs::rename(&temp, file);
    if result.is_err() {
        let _ = fs::remove_file(&temp);
    }
    result?;
    Ok(json)
}

impl GatheringWorld {
    /// Load every region with a navigation map. Regions without configured
    /// sites still exist so the editor can add resources later.
    pub fn load(data_dir: &Path, world: &World) -> Result<Self> {
        let config = Config::load(data_dir)?;
        let mut result = Self::default();
        for region in regions::ALL {
            if world.map(region).is_none() {
                continue;
            }
            let state = RegionGathering::new(region, &config, world)
                .with_context(|| format!("initializing gathering in {region}"))?;
            result.regions.insert(region.to_string(), state);
        }
        result.respawn_all(0);
        Ok(result)
    }

    /// Load per-region resource layouts and respawn newly installed nodes.
    pub fn enable_editor(
        &mut self,
        directory: &Path,
        world: &World,
        terrain: &MonsterPopulation,
    ) -> Result<()> {
        let mut changed = Vec::new();
        for (region, state) in self.regions.iter_mut() {
            if state
                .enable_editor(directory, world, terrain)
                .map_err(|error| anyhow::anyhow!("{error:?}"))?
            {
                changed.push(region.clone());
            }
        }
        let mut serial = self.serial;
        for region in changed {
            if let Some(state) = self.regions.get_mut(&region) {
                state.respawn(0, &mut serial);
            }
        }
        self.serial = serial;
        Ok(())
    }

    pub fn editor_layout(&self, region: &str) -> Option<Value> {
        self.regions.get(region).map(RegionGathering::editor_layout)
    }

    /// The treasure chests of a map, for the monster population to spawn.
    pub fn chests(&self, region: &str) -> ChestLayout {
        let Some(state) = self.regions.get(region) else {
            return ChestLayout::default();
        };
        let pools = state.chests.iter().map(|(species, pool)| {
            let chests = ChestPool {
                sites: pool.sites.clone(),
                count: pool.settings.count as i32,
                respawn_seconds: pool.settings.respawn_seconds as i32,
            };
            (species.clone(), chests)
        });
        ChestLayout {
            pools: pools.collect(),
        }
    }

    /// The authored sites remain valid even after a layout edit removes or
    /// moves a resource.
    pub fn original_site(&self, region: &str, point: Point) -> bool {
        self.regions
            .get(region)
            .is_some_and(|state| state.original_sites.contains(&point))
    }

    pub fn save_layout(
        &mut self,
        region: &str,
        draft: GatheringLayoutDraft,
        world: &World,
        terrain: &MonsterPopulation,
    ) -> Result<Value, WorldEditError> {
        let Some(state) = self.regions.get_mut(region) else {
            return Err(WorldEditError::invalid(format!("Unknown map: {region}")));
        };
        state.save_layout(draft, world, terrain)
    }

    pub fn node(&self, region: &str, id: i64) -> Option<&Node> {
        self.regions
            .get(region)?
            .nodes
            .iter()
            .find(|node| node.id == id && node.hp > 0)
    }

    pub fn node_mut(&mut self, region: &str, id: i64) -> Option<&mut Node> {
        self.regions
            .get_mut(region)?
            .nodes
            .iter_mut()
            .find(|node| node.id == id)
    }

    pub fn respawn_all(&mut self, now: i64) {
        let mut serial = self.serial;
        for (region, state) in &mut self.regions {
            for kind in state.respawn(now, &mut serial) {
                self.respawned.push((region.clone(), kind));
            }
        }
        self.serial = serial;
    }

    /// Map and kind of every node that came back since the last call.
    pub fn take_respawned(&mut self) -> Vec<(String, String)> {
        std::mem::take(&mut self.respawned)
    }

    /// Nodes of one kind on a map, and how many could be used up per hour with
    /// `swing` milliseconds between hits.
    pub fn capacity(&self, region: &str, kind: &str, swing: i64) -> (usize, f64) {
        let Some(state) = self.regions.get(region) else {
            return (0, 0.0);
        };
        let nodes = state.nodes.iter().filter(|node| node.kind == kind);
        let work = i64::from(state.health) * swing;
        let per_hour = nodes
            .clone()
            .map(|node| {
                let round = node.cooldown * 1000 / TICKS_PER_SECOND + work;
                3_600_000.0 / round.max(1) as f64
            })
            .fold(0.0, |all, rate: f64| all + rate);
        (nodes.count(), per_hour)
    }

    pub fn snapshot(&self, region: &str) -> Vec<GatheringState> {
        self.regions
            .get(region)
            .map(RegionGathering::snapshot)
            .unwrap_or_default()
    }

    /// Roll the drop amount for one completed node life. Shares the region
    /// generator with site selection, as Java `Gathering.random` does.
    pub fn roll_amount(&mut self, region: &str, gather_power: i32) -> i32 {
        let upper = (2 + gather_power.clamp(1, 96)) as usize;
        self.regions
            .get_mut(region)
            .map(|state| state.random.range(upper) as i32 + 1)
            .unwrap_or(1)
    }
}

/// Release the resource this actor is working, keeping damage and timers on a
/// retained node like Java `Node.release`.
pub(crate) fn release_work(sim: &mut Sim, actor: i64) {
    let Some((work, region)) = sim.combat.actor_mut(actor).and_then(|combatant| {
        combatant
            .gathering
            .take()
            .map(|work| (work, combatant.region.clone()))
    }) else {
        return;
    };
    let Some(region) = region else {
        return;
    };
    if let Some(node) = sim.gathering.node_mut(&region, work)
        && node.worker == actor
    {
        node.release();
    }
}

#[derive(Debug)]
struct Random {
    state: u64,
}

impl Random {
    fn new(label: &str) -> Self {
        let mut state = 0xcbf2_9ce4_8422_2325_u64;
        for byte in label.bytes() {
            state ^= u64::from(byte);
            state = state.wrapping_mul(0x0000_0100_0000_01b3);
        }
        if state == 0 {
            state = 0x9e37_79b9_7f4a_7c15;
        }
        Self { state }
    }

    fn next(&mut self) -> u64 {
        let mut value = self.state;
        value ^= value >> 12;
        value ^= value << 25;
        value ^= value >> 27;
        self.state = value;
        value.wrapping_mul(0x2545_f491_4f6c_dd1d)
    }

    fn range(&mut self, bound: usize) -> usize {
        if bound <= 1 {
            return 0;
        }
        (self.next() % bound as u64) as usize
    }
}
