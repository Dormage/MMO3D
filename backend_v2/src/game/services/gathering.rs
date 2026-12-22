//! Resource node pools driven by the gathering packet and the five tick clock.
//!
//! Node handles identify one life of a resource, never a fixed site. The
//! layout edit and polygon editor are added with the world editor port; this
//! module currently loads the checked-in sites and respawns them.

use std::collections::{BTreeMap, HashSet};
use std::io::ErrorKind;
use std::path::Path;

use anyhow::{Context, Result, bail};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};

use crate::content::regions;
use crate::game::models::nav::Point;
use crate::game::services::world::World;
use crate::sim::state::Sim;

const TICKS_PER_SECOND: i64 = 100;
const SERIAL_START: i64 = 10_000_000;

pub const HEALTH_DEFAULT: i32 = 10;
pub const REACH: f64 = 1.85;
pub const MAX_REACH: f64 = 45.0;
pub const KINDS: [&str; 2] = ["wood", "ore"];

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Settings {
    pub count: usize,
    #[serde(rename = "respawnSeconds")]
    pub respawn_seconds: i64,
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
    /// Retained for the layout editor port.
    #[allow(dead_code)]
    defaults: IndexMap<String, Pool>,
    #[allow(dead_code)]
    layout: IndexMap<String, Pool>,
    nodes: Vec<Node>,
    health: i32,
    #[allow(dead_code)]
    original_sites: HashSet<Point>,
    random: Random,
}

#[derive(Debug)]
pub struct GatheringWorld {
    regions: IndexMap<String, RegionGathering>,
    serial: i64,
}

impl Default for GatheringWorld {
    fn default() -> Self {
        Self {
            regions: IndexMap::new(),
            serial: SERIAL_START,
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
        let mut defaults = IndexMap::new();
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
            defaults.insert(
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
        let layout = defaults.clone();
        Ok(Self {
            defaults,
            layout,
            nodes,
            health: config.health,
            original_sites,
            random: Random::new(region),
        })
    }

    fn respawn(&mut self, now: i64, serial: &mut i64) {
        // `applyLayout` is a no-op until the world editor port installs an
        // edited layout.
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
            node.id = *serial;
            node.hp = self.health;
        }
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
        for state in self.regions.values_mut() {
            state.respawn(now, &mut serial);
        }
        self.serial = serial;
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

    pub fn snapshot_values(&self, region: &str) -> Vec<serde_json::Value> {
        self.snapshot(region)
            .into_iter()
            .filter_map(|row| serde_json::to_value(row).ok())
            .collect()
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
