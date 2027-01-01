//! One versioned NPC layer per region. Service numbers are protocol IDs,
//! never row indices.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::{Path, PathBuf};

use anyhow::{Context, bail};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

use crate::game::models::nav::{NavigationMap, Point};
use crate::game::models::position::java_round;
use crate::ids::uuid_v4;
use crate::protocol::messages::npc_layout::NpcActor;

const NAMES: [&str; 18] = [
    "Town Trader",
    "Crafting Bench",
    "Banker",
    "Auctioneer",
    "Newbie Guide",
    "Hunter",
    "Blacksmith",
    "Teleporter",
    "Sawmill I",
    "Sawmill II",
    "Sawmill III",
    "Smelter I",
    "Smelter II",
    "Smelter III",
    "Essence Refiner I",
    "Essence Refiner II",
    "Essence Refiner III",
    "Varric · Arena Manager",
];

const ANGLES: [f64; 18] = [
    1.15,
    std::f64::consts::FRAC_PI_2,
    0.0,
    0.0,
    0.87,
    2.0,
    std::f64::consts::FRAC_PI_2,
    0.0,
    std::f64::consts::PI,
    std::f64::consts::PI,
    std::f64::consts::PI,
    std::f64::consts::FRAC_PI_2,
    std::f64::consts::FRAC_PI_2,
    std::f64::consts::FRAC_PI_2,
    -std::f64::consts::FRAC_PI_2,
    -std::f64::consts::FRAC_PI_2,
    -std::f64::consts::FRAC_PI_2,
    -std::f64::consts::FRAC_PI_2,
];

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Row {
    pub id: i32,
    pub key: String,
    pub x: f64,
    pub z: f64,
    pub height: f64,
    pub yaw: f64,
}

impl Row {
    pub fn point(&self) -> Point {
        Point::new(mm(self.x), mm(self.z), mm(self.height))
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct Editor {
    pub revision: String,
    pub sites: Vec<Row>,
    pub catalog: BTreeMap<String, String>,
    pub scenery: Vec<String>,
    #[serde(rename = "cityServices", skip_serializing_if = "Vec::is_empty")]
    pub city_services: Vec<Row>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct Draft {
    pub revision: Option<String>,
    pub sites: Option<Vec<Row>>,
}

#[derive(Debug, Clone)]
struct Version {
    revision: String,
    region: String,
    sites: Vec<Row>,
    services: HashMap<i32, Point>,
    actors: HashMap<i32, Point>,
    packet_actors: Vec<NpcActor>,
    blocked: Vec<bool>,
}

pub struct NpcLayout {
    catalog: BTreeMap<String, String>,
    defaults: HashMap<i32, Row>,
    ambient: HashSet<String>,
    map_connected: Vec<bool>,
    file: PathBuf,
    version: Version,
    previous: Option<String>,
}

fn mm(n: f64) -> i32 {
    java_round(n * 1000.0) as i32
}

fn invalid(message: &str) -> anyhow::Error {
    anyhow::anyhow!("{message}")
}

fn city_service(region: &str, id: i32) -> bool {
    matches!(region, "town" | "desert") && matches!(id, 103 | 104 | SMITH | 109..=117)
        || (region, id) == ("town", 105)
}

/// Service number of the blacksmith, who came back after the guides.
const SMITH: i32 = 107;

/// The guides who give new players their first quest.
fn guide(region: &str, id: i32) -> bool {
    matches!((region, id), ("town", 105) | ("desert", 1502))
}

fn resident_marker(region: &str) -> Option<&'static str> {
    match region {
        "town" => Some("greenmarchStaffed"),
        "desert" => Some("bazaarStaffed"),
        _ => None,
    }
}

impl NpcLayout {
    pub fn new(
        map: &NavigationMap,
        directory: &Path,
        data_dir: &Path,
        content_dir: &Path,
    ) -> anyhow::Result<Self> {
        Self::load(map, directory, data_dir, content_dir, false)
    }

    pub(crate) fn with_defaults(
        map: &NavigationMap,
        directory: &Path,
        data_dir: &Path,
        content_dir: &Path,
    ) -> anyhow::Result<Self> {
        Self::load(map, directory, data_dir, content_dir, true)
    }

    fn load(
        map: &NavigationMap,
        directory: &Path,
        data_dir: &Path,
        content_dir: &Path,
        use_defaults: bool,
    ) -> anyhow::Result<Self> {
        let file = directory.join(format!("{}-npcs.json", map.region()));
        let mut map_connected = vec![false; map.size()];
        for point in map.walkable_surfaces() {
            let id = map.surface(point, 0);
            if id >= 0 {
                map_connected[id as usize] = true;
            }
        }
        let mut catalog = BTreeMap::new();
        let roster_text = std::fs::read_to_string(data_dir.join("townsfolk.json"))
            .with_context(|| format!("reading {}", data_dir.join("townsfolk.json").display()))?;
        let roster: Map<String, Value> =
            serde_json::from_str(&roster_text).context("parsing data/townsfolk.json")?;
        let mut ambient = HashSet::new();
        for (key, value) in roster {
            let data = value
                .as_object()
                .ok_or_else(|| invalid("Invalid townsfolk catalog"))?;
            let name = data.get("name").and_then(Value::as_str).unwrap_or("");
            let role = data.get("role").and_then(Value::as_str).unwrap_or("");
            if data.get("ambient").and_then(Value::as_bool) == Some(true)
                || data.get("ambient_region").and_then(Value::as_str) == Some(map.region())
            {
                ambient.insert(key.clone());
                catalog.insert(key, format!("{name} · {role} (scenery)"));
            } else {
                catalog.insert(key, format!("{name} · {role}"));
            }
        }
        let mut defaults: HashMap<i32, Row> = HashMap::new();
        let mut order = Vec::new();
        for (index, name) in NAMES.iter().enumerate() {
            let id = 101 + index as i32;
            // The gate is placed elsewhere.
            if id == 108 {
                continue;
            }
            let officer = match (map.region(), id) {
                ("town", 103) => Some("aurelia"),
                ("town", 104) => Some("loren"),
                ("desert", 103) => Some("nadira"),
                ("desert", 104) => Some("rafiq"),
                _ => None,
            };
            let label = if id == 101 && map.region() == "ruins2" {
                "Marra Ninekeys · Black Market".to_string()
            } else {
                officer
                    .and_then(|key| catalog.get(key))
                    .cloned()
                    .unwrap_or_else(|| (*name).to_string())
            };
            catalog.insert(format!("service_{id}"), label);
            let mut point = map.services().get(&id).copied();
            if id == 101 && map.region() == "ruins2" {
                point = Some(Point::new(4000, -21000, 2450));
            }
            if let Some(point) = point {
                let row = Row {
                    id,
                    key: format!("service_{id}"),
                    x: point.x as f64 / 1000.0,
                    z: point.y as f64 / 1000.0,
                    height: point.height as f64 / 1000.0,
                    yaw: match (map.region(), id) {
                        ("ruins2", 101) => 0.0,
                        ("desert", 103 | 112..=114) => -90.0,
                        ("desert", 109..=111 | 115..=117) => 90.0,
                        _ => ANGLES[index].to_degrees(),
                    },
                };
                if defaults.insert(id, row).is_none() {
                    order.push(id);
                }
            }
        }
        let posts_text = std::fs::read_to_string(content_dir.join("npc_posts.json"))
            .with_context(|| format!("reading {}", content_dir.join("npc_posts.json").display()))?;
        let posts: Map<String, Value> =
            serde_json::from_str(&posts_text).context("parsing npc_posts.json")?;
        if let Some(rows) = posts.get(map.region()) {
            let rows: Vec<Row> = serde_json::from_value(rows.clone())
                .with_context(|| format!("parsing NPC posts for {}", map.region()))?;
            for row in rows {
                let id = row.id;
                if defaults.insert(id, row).is_none() {
                    order.push(id);
                }
            }
        }
        let mut market = Vec::new();
        let market_file = match map.region() {
            "ruins2" => Some("black_market_posts.json"),
            "desert" => Some("bazaar_posts.json"),
            "town" => Some("greenmarch_posts.json"),
            _ => None,
        };
        if let Some(filename) = market_file {
            let path = data_dir.join(filename);
            market = serde_json::from_str::<Vec<Row>>(
                &std::fs::read_to_string(&path).with_context(|| format!("reading {filename}"))?,
            )
            .with_context(|| format!("parsing {filename}"))?;
            for post in &market {
                if !ambient.contains(&post.key) || defaults.insert(post.id, post.clone()).is_some()
                {
                    bail!("Invalid market post {}", post.id);
                }
                order.push(post.id);
            }
        }
        // Interactive city residents share their posts with the offline client.
        // Keep them separate from the cosmetic crowd and optional quest cast.
        let mut contacts = Vec::new();
        if resident_marker(map.region()).is_some() {
            let path = data_dir.join("city_contacts.json");
            let mut cities: HashMap<String, Vec<Row>> = serde_json::from_slice(
                &std::fs::read(&path).with_context(|| format!("reading {}", path.display()))?,
            )
            .context("parsing city_contacts.json")?;
            contacts = cities.remove(map.region()).unwrap_or_default();
            for post in &contacts {
                if (post.id < 1000 && post.id != SMITH)
                    || !catalog.contains_key(&post.key)
                    || ambient.contains(&post.key)
                    || defaults.insert(post.id, post.clone()).is_some()
                {
                    bail!("Invalid city contact {}", post.id);
                }
                order.push(post.id);
            }
        }
        let mut rows: Vec<Row> = order
            .into_iter()
            .filter(|&id| {
                use_defaults
                    || city_service(map.region(), id)
                    || contacts.iter().any(|post| post.id == id)
                    || (map.region() == "ruins2" && id == 101)
                    || (market_file.is_some() && ambient.contains(&defaults[&id].key))
            })
            .map(|id| defaults[&id].clone())
            .collect();
        let mut previous = None;
        if file.exists() {
            let text = std::fs::read_to_string(&file)
                .with_context(|| format!("reading {}", file.display()))?;
            contacts.extend(
                defaults
                    .get(&105)
                    .filter(|_| map.region() == "town")
                    .cloned(),
            );
            previous = Some(text.clone());
            rows = validate_rows(
                &text,
                &catalog,
                &defaults,
                &map_connected,
                map,
                &market,
                &contacts,
            )?;
        }
        let version = build(map, rows, &map_connected, &ambient)?;
        Ok(Self {
            catalog,
            ambient,
            defaults,
            map_connected,
            file,
            version,
            previous,
        })
    }

    fn approach(map: &NavigationMap, map_connected: &[bool], blocked: &[bool], row: &Row) -> Point {
        let point = row.point();
        for offset in [0, 45, -45, 90, -90, 135, -135, 180] {
            let angle = (row.yaw + offset as f64).to_radians();
            let goal = Point::new(
                point.x + mm(1.65 * angle.sin()),
                point.y + mm(1.65 * angle.cos()),
                point.height,
            );
            let cell = map.nearest_where(goal, 550, 450, |id| {
                map_connected[id as usize]
                    && !blocked[id as usize]
                    && map.unique_surface(map.point(id).horizontal()) == id
            });
            if cell >= 0 {
                return map.point(cell);
            }
        }
        let cell = map.nearest_where(point, 2100, 750, |id| !blocked[id as usize]);
        if cell < 0 { point } else { map.point(cell) }
    }

    /// The cells of the map that the stations of this layout stand on.
    pub fn blocked(&self) -> &[bool] {
        &self.version.blocked
    }

    pub fn service(&self, id: i32) -> Option<Point> {
        self.version.services.get(&id).copied()
    }

    pub fn actor(&self, id: i32) -> Option<Point> {
        self.version.actors.get(&id).copied()
    }

    pub fn rows(&self) -> &[Row] {
        &self.version.sites
    }

    /// NPC identities known to the region, including catalog entries that
    /// are not currently placed. Quest validation uses this set.
    pub fn known_ids(&self) -> Vec<i32> {
        let mut ids: std::collections::BTreeSet<i32> = self
            .defaults
            .values()
            .filter(|row| !self.ambient.contains(&row.key))
            .map(|row| row.id)
            .collect();
        for row in &self.version.sites {
            if self.ambient.contains(&row.key) {
                ids.remove(&row.id);
            } else {
                ids.insert(row.id);
            }
        }
        ids.into_iter().collect()
    }

    pub fn label(&self, id: i32) -> String {
        for row in &self.version.sites {
            if row.id == id {
                return self
                    .catalog
                    .get(&row.key)
                    .cloned()
                    .unwrap_or_else(|| row.key.clone());
            }
        }
        format!("NPC {id}")
    }

    pub fn region(&self) -> &str {
        &self.version.region
    }

    pub fn packet_actors(&self) -> &[NpcActor] {
        &self.version.packet_actors
    }

    pub fn editor(&self) -> Editor {
        let mut city_services: Vec<_> = self
            .defaults
            .values()
            .filter(|row| city_service(self.region(), row.id))
            .cloned()
            .collect();
        city_services.sort_by_key(|row| row.id);
        Editor {
            city_services,
            revision: self.version.revision.clone(),
            sites: self.version.sites.clone(),
            catalog: self.catalog.clone(),
            scenery: self
                .catalog
                .keys()
                .filter(|k| self.ambient.contains(*k))
                .cloned()
                .collect(),
        }
    }

    pub fn save(&mut self, map: &NavigationMap, draft: Draft) -> anyhow::Result<Editor> {
        let Some(revision) = draft.revision else {
            bail!("NPCs changed. Reload the map.");
        };
        if revision != self.version.revision {
            bail!("NPCs changed. Reload the map.");
        }
        let Some(sites) = draft.sites else {
            bail!("Missing NPCs.");
        };
        let rows = validate_rows_value(
            sites,
            &self.catalog,
            &self.defaults,
            &self.map_connected,
            map,
        )?;
        let next = build(map, rows, &self.map_connected, &self.ambient)?;
        if let Some(parent) = self.file.parent() {
            std::fs::create_dir_all(parent)
                .with_context(|| format!("creating {}", parent.display()))?;
        }
        let current = if self.file.exists() {
            Some(std::fs::read_to_string(&self.file)?)
        } else {
            None
        };
        if self.previous != current {
            bail!("NPC file changed externally. Restart and reload.");
        }
        // Keep the existing array format. Remember explicit removals, even
        // when an editor deletes every last guard and bystander.
        let mut saved = serde_json::to_value(&next.sites)?;
        if self.region() == "ruins2"
            && let Some(i) = next.sites.iter().position(|row| row.id == 101)
        {
            saved[i]["marketStaffed"] = Value::Bool(true);
            saved[i]["marketActivities"] = Value::Bool(true);
        }
        if let Some(marker) = resident_marker(self.region())
            && !next.sites.is_empty()
        {
            saved[0][marker] = Value::Bool(true);
            saved[0]["cityContacts"] = Value::Bool(true);
            saved[0]["cityGuide"] = Value::Bool(true);
            saved[0]["citySmith"] = Value::Bool(true);
        }
        let json = serde_json::to_string(&saved)?;
        let parent = self.file.parent().expect("NPC file has a parent");
        let temp = parent.join(format!("npcs-{}.tmp", uuid_v4()));
        std::fs::write(&temp, &json)?;
        let result = std::fs::rename(&temp, &self.file);
        if result.is_err() {
            let _ = std::fs::remove_file(&temp);
        }
        result?;
        self.previous = Some(json);
        self.version = next;
        Ok(self.editor())
    }
}

// Upgrade a legacy staffed square in memory. Leave custom placements and
// IDs intact, skip occupied posts, and flank the actual dealer if moved.
fn staff_market(
    map: &NavigationMap,
    connected: &[bool],
    rows: &mut Vec<Row>,
    market: &[Row],
    dealer: Option<&Row>,
) {
    for post in market {
        if rows.len() >= 160
            || rows
                .iter()
                .any(|r| r.id == post.id || (r.key == post.key && post.key != "ninekeys_guard"))
        {
            continue;
        }
        let mut row = post.clone();
        if let Some(dealer) = dealer
            && matches!(post.id, 1110 | 1111)
            && (dealer.x != 4. || dealer.z != -21. || dealer.yaw != 0.)
        {
            let (sin, cos) = dealer.yaw.to_radians().sin_cos();
            let x = dealer.x + (post.x - 4.) * cos + (post.z + 21.) * sin;
            let z = dealer.z - (post.x - 4.) * sin + (post.z + 21.) * cos;
            let cell = map.nearest(Point::new(mm(x), mm(z), mm(dealer.height)), 550, 750);
            if cell < 0 {
                continue;
            }
            let point = map.point(cell);
            if !connected[cell as usize] || map.unique_surface(point.horizontal()) != cell {
                continue;
            }
            row.x = point.x as f64 / 1000.;
            row.z = point.y as f64 / 1000.;
            row.height = point.height as f64 / 1000.;
            row.yaw = (dealer.yaw + row.yaw) % 360.;
        }
        // Leave room around workshops an operator may have moved into the plaza.
        if resident_marker(map.region()).is_some()
            && rows.iter().any(|r| {
                station_box(map.region(), r.id)
                    .is_some_and(|size| station_distance(r, size, row.point()) < 0.65)
            })
        {
            continue;
        }
        if !rows.iter().any(|other| too_close(&row, other)) {
            rows.push(row);
        }
    }
}

/// The radius of the body in player.tscn, in metres.
const PLAYER_RADIUS: f64 = 0.3;

/// Half the width and depth of a station, with its turning margin and the
/// offset of its box, in metres. Matches the collision boxes that
/// scripts/town_furniture.gd and `_dealer()` in scripts/town_services.gd build.
/// Villagers never block the way.
fn station_box(region: &str, id: i32) -> Option<(f64, f64, f64)> {
    let level = f64::from((id - 109).rem_euclid(3) + 1);
    let (width, depth, offset) = match id {
        101 if region == "ruins2" => (1., 0.8, 0.),
        101 | SMITH => (1.48, 1.22, 0.),
        102 => (2.2, 1.05, 0.),
        103 => (1.58, 1.36, 0.),
        104 => (3.46, 1.45, 0.),
        105 => (0.84, 0.78, 0.),
        106 => (1.18, 0.78, 0.15),
        109..=111 => (1.7 + 0.38 * level, 1.36, 0.),
        112..=117 => (1.48 + 0.45 * level, 1.78, 0.),
        118 => (1.25, 0.72, 0.),
        _ => return None,
    };
    let margin = match id {
        103 | SMITH => 0.18,
        109..=117 if region == "desert" => 0.28,
        _ => 0.,
    };
    Some((width / 2. + margin, depth / 2. + margin, offset))
}

/// Horizontal clearance to the edge of a rotated station on the same floor.
fn station_distance(row: &Row, size: (f64, f64, f64), point: Point) -> f64 {
    if (f64::from(point.height) / 1000. - row.height).abs() >= 1.8 {
        return f64::INFINITY;
    }
    let (half_x, half_z, offset) = size;
    let dx = f64::from(point.x) / 1000. - row.x;
    let dz = f64::from(point.y) / 1000. - row.z;
    let (sin, cos) = row.yaw.to_radians().sin_cos();
    let x = ((dx * cos - dz * sin) - offset).abs() - half_x;
    let z = (dx * sin + dz * cos).abs() - half_z;
    x.max(0.).hypot(z.max(0.))
}

/// Every cell where a player's body would touch a station.
fn blocked_cells(map: &NavigationMap, rows: &[Row]) -> Vec<bool> {
    let boxes: Vec<_> = rows
        .iter()
        .filter_map(|row| station_box(map.region(), row.id).map(|size| (row, size)))
        .collect();
    (0..map.size() as i32)
        .map(|id| {
            let point = map.point(id);
            boxes
                .iter()
                .any(|(row, size)| station_distance(row, *size, point) < PLAYER_RADIUS)
        })
        .collect()
}

fn too_close(a: &Row, b: &Row) -> bool {
    let a = a.point();
    let b = b.point();
    a.horizontal().distance_squared(b.horizontal()) < 1_000_000
        && (a.height - b.height).abs() < 2000
}

fn validate_rows(
    text: &str,
    catalog: &BTreeMap<String, String>,
    defaults: &HashMap<i32, Row>,
    connected: &[bool],
    map: &NavigationMap,
    market: &[Row],
    contacts: &[Row],
) -> anyhow::Result<Vec<Row>> {
    let saved: Vec<Value> = serde_json::from_str(text).context("Invalid NPC file")?;
    let staffed = saved
        .iter()
        .any(|r| r["id"] == 101 && r["marketStaffed"] == true);
    let with_activities = saved
        .iter()
        .any(|r| r["id"] == 101 && r["marketActivities"] == true);
    let marked = |marker: &str| saved.is_empty() || saved.iter().any(|r| r[marker] == true);
    let contacts: Vec<Row> = contacts
        .iter()
        .filter(|post| {
            !marked(match post.id {
                SMITH => "citySmith",
                id if guide(map.region(), id) => "cityGuide",
                _ => "cityContacts",
            })
        })
        .cloned()
        .collect();
    let add_residents = resident_marker(map.region())
        .is_some_and(|marker| !saved.iter().any(|r| r[marker] == true));
    let mut rows: Vec<Row> = serde_json::from_value(Value::Array(saved))?;
    if map.region() == "ruins2"
        && !with_activities
        && !market.is_empty()
        && let Some(dealer) = rows.iter().find(|row| row.id == 101).cloned()
    {
        rows = validate_rows_value(rows, catalog, defaults, connected, map)?;
        // Preserve deletions in the first version of the staffed market.
        let additions: Vec<_> = market
            .iter()
            .filter(|post| !staffed || post.id >= 1114)
            .cloned()
            .collect();
        staff_market(map, connected, &mut rows, &additions, Some(&dealer));
    }
    // Only migrate exact pre-renovation counter and watch posts. Old
    // furniture positions cannot be validated as editor ground.
    if map.region() == "town" {
        for row in &mut rows {
            let point = row.point();
            let legacy = matches!(
                (row.id, point.x, point.y, point.height),
                (103, -13250, -8550, 0)
                    | (104, 32250, 4250, 0)
                    | (104, 24300, 5250, 0)
                    | (1006, -16750, -8250, 0)
                    | (1007, -8250, -8250, 0)
            );
            if legacy
                && let Some(new) = defaults.get(&row.id)
                && row.key == new.key
            {
                *row = new.clone();
            }
        }
    }
    // Check clearance against the renovated positions, including any moved counters.
    if add_residents && rows.iter().any(|r| matches!(r.id, 103 | 104)) {
        staff_market(map, connected, &mut rows, market, None);
    }
    staff_market(map, connected, &mut rows, &contacts, None);
    validate_rows_value(rows, catalog, defaults, connected, map)
}

// The previous authored crew stood between editor grid cells. Those exact
// posts must still round-trip when an operator saves a different market edit.
fn original_market_post(region: &str, row: &Row, original: Option<&Row>) -> bool {
    const POSTS: [(i32, i32); 10] = [
        (7, -8),
        (-2, -18),
        (18, -31),
        (9, -19),
        (-2, -16),
        (-5, -31),
        (16, -31),
        (8, -37),
        (-3, -31),
        (9, -21),
    ];
    region == "ruins2"
        && (1100..=1109).contains(&row.id)
        && original.is_some_and(|r| r.key == row.key)
        && {
            let (x, z) = POSTS[(row.id - 1100) as usize];
            row.point() == Point::new(x * 1000, z * 1000, 2450)
        }
}

fn validate_rows_value(
    rows: Vec<Row>,
    catalog: &BTreeMap<String, String>,
    defaults: &HashMap<i32, Row>,
    connected: &[bool],
    map: &NavigationMap,
) -> anyhow::Result<Vec<Row>> {
    if rows.len() > 160 {
        bail!("Limit per region is 160 NPCs.");
    }
    let mut ids = std::collections::HashSet::new();
    let mut out: Vec<Row> = Vec::new();
    for row in rows {
        if row.key.is_empty()
            || !catalog.contains_key(&row.key)
            || !ids.insert(row.id)
            || (row.key.starts_with("service_") && row.key != format!("service_{}", row.id))
            || (!row.key.starts_with("service_") && row.id < 1000)
        {
            bail!("Invalid or duplicate NPC identity.");
        }
        if ![row.x, row.z, row.height, row.yaw]
            .iter()
            .all(|value| value.is_finite())
            || row.x.abs() > 500.0
            || row.z.abs() > 500.0
            || row.height.abs() > 500.0
            || row.yaw.abs() > 360.0
        {
            bail!("Invalid NPC transform.");
        }
        let point = row.point();
        let original = defaults.get(&row.id);
        let unchanged =
            original.is_some_and(|value| value.key == row.key && value.point() == point);
        if !unchanged && !original_market_post(map.region(), &row, original) {
            let cell = map.surface(point, 0);
            if cell < 0
                || connected.get(cell as usize).copied() != Some(true)
                || map.point(cell) != point
                || map.unique_surface(point.horizontal()) != cell
            {
                bail!("Place NPCs on unambiguous walkable ground.");
            }
        }
        if out.iter().any(|other| too_close(&row, other)) {
            bail!("Keep NPCs at least 1 m apart.");
        }
        out.push(row);
    }
    Ok(out)
}

fn build(
    map: &NavigationMap,
    rows: Vec<Row>,
    connected: &[bool],
    ambient: &HashSet<String>,
) -> anyhow::Result<Version> {
    let mut services = HashMap::new();
    let mut actors = HashMap::new();
    let mut packet_actors = Vec::with_capacity(rows.len());
    let blocked = blocked_cells(map, &rows);
    for row in &rows {
        let point = row.point();
        if row.id < 1000 {
            services.insert(row.id, point);
        }
        if !ambient.contains(&row.key) {
            actors.insert(row.id, point);
        }
        let target = NpcLayout::approach(map, connected, &blocked, row);
        packet_actors.push(NpcActor {
            id: row.id,
            key: row.key.clone(),
            pos: [point.x, point.height, point.y],
            yaw: java_round(row.yaw * 1000.0),
            approach: [target.x, target.height, target.y],
        });
    }
    Ok(Version {
        revision: uuid_v4(),
        region: map.region().to_string(),
        sites: rows,
        services,
        actors,
        packet_actors,
        blocked,
    })
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
    use crate::game::models::position::WorldPosition;
    use crate::protocol::NetEncodable;

    fn paths() -> (NavigationMap, std::path::PathBuf, std::path::PathBuf) {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let map = NavigationMap::load(&root.join("backend_v2/maps/town.nav")).unwrap();
        (map, root.join("data"), root.join("backend_v2/data"))
    }

    #[test]
    fn defaults_include_services_and_posts_without_the_gate() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        let layout = NpcLayout::with_defaults(&map, directory.path(), &data, &content).unwrap();
        assert_eq!(layout.label(101), "Town Trader");
        assert!(layout.service(101).is_some());
        assert!(layout.service(108).is_none());
        assert!(layout.actor(1000).is_some());
        assert!(layout.rows().len() > 10);
        let message = crate::protocol::messages::npc_layout::NpcLayoutMessage {
            region: layout.region(),
            actors: layout.packet_actors(),
        };
        let packet =
            crate::protocol::messages::test_decode::npc_layout(&message.payload().unwrap())
                .unwrap();
        assert_eq!(packet["region"], "town");
        assert!(packet["actors"].as_array().unwrap().len() == layout.rows().len());
    }

    #[test]
    fn ruins2_trader_is_the_black_market_vendor() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let map = NavigationMap::load(&root.join("backend_v2/maps/ruins2.nav")).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let layout = NpcLayout::with_defaults(
            &map,
            directory.path(),
            &root.join("data"),
            &root.join("backend_v2/data"),
        )
        .unwrap();
        assert_eq!(layout.label(101), "Marra Ninekeys · Black Market");
        assert_eq!(layout.service(101), Some(Point::new(4000, -21000, 2450)));
    }

    #[test]
    fn only_the_ground_under_a_station_is_blocked_and_it_moves_along() {
        use crate::game::models::movement::MovementOwner::Manual;
        use crate::game::services::movement::MovementPlanner;
        let (mut map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        let mut layout = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        map.set_blocked(layout.blocked().to_vec());
        let mut planner = MovementPlanner::new(&map);
        let from = map.point(map.nearest(map.spawn(), 750, 500));
        let mut sites = layout.editor().sites;
        let smelter = sites.iter_mut().find(|row| row.id == 114).unwrap();
        let old = map.point(map.surface(smelter.point(), 750)).horizontal();
        assert!(planner.route(&map, Manual, from, old).is_none());
        // Move it right onto the spawn. Whoever stands there can still leave.
        let spot = map
            .walkable_surfaces()
            .into_iter()
            .filter(|p| map.unique_surface(p.horizontal()) >= 0)
            .filter(|p| {
                sites.iter().all(|r| {
                    r.point().horizontal().distance_squared(p.horizontal()) > 6_000 * 6_000
                })
            })
            .min_by_key(|p| p.horizontal().distance_squared(from.horizontal()))
            .unwrap();
        let smelter = sites.iter_mut().find(|row| row.id == 114).unwrap();
        smelter.x = f64::from(spot.x) / 1000.;
        smelter.z = f64::from(spot.y) / 1000.;
        smelter.height = f64::from(spot.height) / 1000.;
        assert!(
            planner
                .route(&map, Manual, from, spot.horizontal())
                .is_some()
        );
        let revision = Some(layout.editor().revision);
        layout
            .save(
                &map,
                Draft {
                    revision,
                    sites: Some(sites),
                },
            )
            .unwrap();
        map.set_blocked(layout.blocked().to_vec());
        assert!(planner.route(&map, Manual, from, old).is_some());
        assert!(
            planner
                .route(&map, Manual, from, spot.horizontal())
                .is_none()
        );
        // Every counter keeps a free, reachable place in front of it.
        for actor in layout.packet_actors() {
            let front = WorldPosition::new(actor.approach[0], actor.approach[2]);
            assert!(
                planner.route(&map, Manual, from, front).is_some(),
                "{}",
                actor.id
            );
        }
    }

    #[test]
    fn city_residents_are_scenery_and_saved_edits_survive_reload() {
        for (city, first, count) in [("desert", 1300, 12), ("town", 1400, 14)] {
            let root = Path::new(env!("CARGO_MANIFEST_DIR"));
            let map = NavigationMap::load(&root.join(format!("maps/{city}.nav"))).unwrap();
            let dir = tempfile::tempdir().unwrap();
            let file = dir.path().join(format!("{city}-npcs.json"));
            let load = || {
                NpcLayout::new(&map, dir.path(), &root.join("../data"), &root.join("data")).unwrap()
            };
            let layout = load();
            let editor = layout.editor();
            let mut services = editor.sites.clone();
            services.retain(|row| row.id < 1000);
            assert_eq!(
                editor.sites.len(),
                services.len()
                    + count as usize
                    + editor.sites.iter().filter(|r| r.id >= 1500).count()
            );
            for id in first..first + count {
                let row = editor.sites.iter().find(|r| r.id == id).unwrap();
                assert!(editor.scenery.contains(&row.key) && editor.catalog.contains_key(&row.key));
                assert!(layout.actor(id).is_none() && !layout.known_ids().contains(&id));
                assert!(layout.packet_actors().iter().any(|r| r.id == id));
                let cell = map.nearest(row.point(), 500, 500);
                assert!(cell >= 0 && layout.map_connected[cell as usize], "{row:?}");
                assert!(!layout.blocked()[cell as usize], "{row:?}");
            }
            std::fs::write(&file, serde_json::to_string(&services).unwrap()).unwrap();
            let mut upgraded = load();
            let sorted = |rows: &[Row]| {
                let mut rows = rows.to_vec();
                rows.sort_by_key(|row| row.id);
                rows
            };
            assert_eq!(sorted(upgraded.rows()), sorted(&editor.sites));
            let mut sites = upgraded.editor().sites;
            sites.retain(|r| r.id != first + count - 1);
            sites.iter_mut().find(|r| r.id == first + 8).unwrap().yaw = 67.;
            upgraded
                .save(
                    &map,
                    Draft {
                        revision: Some(upgraded.editor().revision),
                        sites: Some(sites.clone()),
                    },
                )
                .unwrap();
            assert_eq!(load().rows(), sites);
            std::fs::write(&file, "[]").unwrap();
            assert!(load().rows().is_empty());
        }
    }

    #[test]
    fn city_contacts_are_reachable_and_follow_editor_changes() {
        use crate::game::services::pathfinder::MovementPathfinder;
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        for (city, id, key) in [("town", 1500, "tobin"), ("desert", 1501, "qadir")] {
            let map = NavigationMap::load(&root.join(format!("maps/{city}.nav"))).unwrap();
            let dir = tempfile::tempdir().unwrap();
            let load = || {
                NpcLayout::new(&map, dir.path(), &root.join("../data"), &root.join("data")).unwrap()
            };
            let layout = load();
            let editor = layout.editor();
            assert!(editor.catalog.contains_key(key) && !editor.scenery.contains(&key.to_string()));
            let npc = layout
                .packet_actors()
                .iter()
                .find(|npc| npc.id == id)
                .unwrap();
            assert_eq!(npc.key, key);
            let [x, h, z] = npc.approach;
            let goal = Point::new(x, z, h);
            let start = map.nearest(map.spawn(), 750, 500);
            let cell = map.surface(goal, 0);
            assert!(cell >= 0 && !layout.blocked()[cell as usize]);
            assert!(
                layout
                    .actor(id)
                    .unwrap()
                    .horizontal()
                    .distance_squared(goal.horizontal())
                    <= 2450 * 2450
            );
            let mut finder = MovementPathfinder::new(&map);
            assert_eq!(
                finder.find_path(&map, start, cell, 100_000).last(),
                Some(&goal)
            );

            // A previously staffed layout gets the new NPC without bringing
            // back a removed bystander. Saving a move or deletion is final.
            let mut old = serde_json::to_value(&editor.sites[..1]).unwrap();
            old[0][resident_marker(city).unwrap()] = Value::Bool(true);
            let file = dir.path().join(format!("{city}-npcs.json"));
            std::fs::write(&file, old.to_string()).unwrap();
            let mut upgraded = load();
            // The guide and the blacksmith are new as well.
            assert_eq!(upgraded.rows().len(), 4);
            assert!(upgraded.rows().iter().any(|row| guide(city, row.id)));
            let mut edit = upgraded.editor();
            let row = edit.sites.iter_mut().find(|r| r.id == id).unwrap();
            row.x = x as f64 / 1000.;
            row.z = z as f64 / 1000.;
            row.height = h as f64 / 1000.;
            row.yaw = 67.;
            upgraded
                .save(
                    &map,
                    Draft {
                        revision: Some(edit.revision),
                        sites: Some(edit.sites),
                    },
                )
                .unwrap();
            let mut moved = load();
            assert_eq!(moved.actor(id), Some(goal));
            let packet = moved
                .packet_actors()
                .iter()
                .find(|npc| npc.id == id)
                .unwrap();
            assert_eq!(packet.pos, [x, h, z]);
            assert_eq!(packet.yaw, 67000);
            let mut edit = moved.editor();
            edit.sites.retain(|row| row.id != id);
            moved
                .save(
                    &map,
                    Draft {
                        revision: Some(edit.revision),
                        sites: Some(edit.sites),
                    },
                )
                .unwrap();
            assert!(load().actor(id).is_none());
        }
    }

    #[test]
    fn the_blacksmith_and_a_guide_arrive_in_saved_layouts() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        for (city, id) in [("town", 105), ("desert", 1502)] {
            let map = NavigationMap::load(&root.join(format!("maps/{city}.nav"))).unwrap();
            let dir = tempfile::tempdir().unwrap();
            let load = || {
                NpcLayout::new(&map, dir.path(), &root.join("../data"), &root.join("data")).unwrap()
            };
            let spot = load().rows().iter().find(|r| r.id == 103).cloned().unwrap();
            let home = load().service(SMITH).unwrap();
            let file = dir.path().join(format!("{city}-npcs.json"));
            // Layouts from before the blacksmith left keep the place they had.
            let [x, height, z] = {
                let layout = load();
                let counter = layout.packet_actors().iter().find(|r| r.id == 104);
                counter.unwrap().approach.map(|mm| f64::from(mm) / 1000.)
            };
            let other = Row {
                x,
                z,
                height,
                ..spot.clone()
            };
            let mut old = serde_json::to_value([&spot, &other]).unwrap();
            old[1]["id"] = Value::from(SMITH);
            old[1]["key"] = Value::from("service_107");
            std::fs::write(&file, old.to_string()).unwrap();
            assert_ne!(load().service(SMITH), Some(home));
            let mut old = serde_json::to_value([&spot]).unwrap();
            old[0]["cityContacts"] = Value::Bool(true);
            std::fs::write(&file, old.to_string()).unwrap();
            let mut layout = load();
            assert_eq!(layout.service(SMITH), Some(home));
            assert!(layout.actor(id).is_some(), "{city}");
            assert!(layout.actor(1500).or(layout.actor(1501)).is_none());
            // Whoever removes them in the editor does not get them back.
            let mut edit = layout.editor();
            edit.sites.retain(|row| row.id != id && row.id != SMITH);
            let draft = Draft {
                revision: Some(edit.revision),
                sites: Some(edit.sites),
            };
            layout.save(&map, draft).unwrap();
            assert!(load().actor(id).or(load().service(SMITH)).is_none());
        }
    }

    #[test]
    fn market_crowd_is_editable_without_granting_interaction() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        let map = NavigationMap::load(&root.join("maps/ruins2.nav")).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let load = || {
            NpcLayout::new(
                &map,
                directory.path(),
                &root.join("../data"),
                &root.join("data"),
            )
            .unwrap()
        };
        let mut layout = load();
        let mut sites = layout.editor().sites;
        assert_eq!(sites.len(), 23);
        let editor = layout.editor();
        for row in sites.iter().filter(|r| r.id >= 1114) {
            let key = &row.key;
            assert!(editor.scenery.contains(key));
            assert!(editor.catalog.contains_key(key));
        }
        assert_eq!(
            sites.iter().filter(|r| r.key == "ninekeys_guard").count(),
            4
        );
        assert_eq!(layout.actor(101), layout.service(101));
        let known = layout.known_ids();
        for row in sites.iter().filter(|r| r.id >= 1000) {
            assert!(layout.actor(row.id).is_none());
            assert!(!known.contains(&row.id));
            let cell = map.nearest(row.point(), 500, 500);
            assert!(cell >= 0 && layout.map_connected[cell as usize], "{row:?}");
        }
        let guard = sites.iter_mut().find(|r| r.id == 1110).unwrap();
        let point = map.point(map.nearest(Point::new(1250, -20250, 2450), 550, 750));
        guard.x = point.x as f64 / 1000.;
        guard.z = point.y as f64 / 1000.;
        guard.height = point.height as f64 / 1000.;
        guard.yaw = 47.;
        sites.retain(|r| r.id != 1113 && r.id != 1115);
        layout
            .save(
                &map,
                Draft {
                    revision: Some(layout.editor().revision),
                    sites: Some(sites.clone()),
                },
            )
            .unwrap();
        let loaded = load();
        assert_eq!(loaded.rows(), sites);
        let wire = loaded
            .packet_actors()
            .iter()
            .find(|a| a.id == 1110)
            .unwrap();
        assert_eq!(wire.pos, [point.x, point.height, point.y]);
        assert_eq!(wire.yaw, 47000);
        assert!(loaded.packet_actors().iter().all(|a| a.id != 1113));
    }

    #[test]
    fn saved_market_follows_the_dealer_once_and_respects_user_edits() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        let map = NavigationMap::load(&root.join("maps/ruins2.nav")).unwrap();
        let directory = tempfile::tempdir().unwrap();
        let file = directory.path().join("ruins2-npcs.json");
        let load = || {
            NpcLayout::new(
                &map,
                directory.path(),
                &root.join("../data"),
                &root.join("data"),
            )
            .unwrap()
        };
        let p = map.point(map.nearest(Point::new(4250, -24250, 2450), 550, 750));
        let dealer = Row {
            id: 101,
            key: "service_101".into(),
            x: p.x as f64 / 1000.,
            z: p.y as f64 / 1000.,
            height: p.height as f64 / 1000.,
            yaw: 90.,
        };
        let saved = vec![
            dealer.clone(),
            Row {
                id: 1100,
                key: "kest".into(),
                x: 7.,
                z: -8.,
                height: 2.45,
                yaw: -21.,
            },
        ];
        std::fs::write(&file, serde_json::to_string(&saved).unwrap()).unwrap();
        let mut layout = load();
        assert_eq!(layout.service(101), Some(p));
        assert_eq!(layout.rows()[1], saved[1]);
        for id in [1110, 1111] {
            let post = layout.rows().iter().find(|r| r.id == id).unwrap();
            assert!((post.x - dealer.x).abs() < 0.6 && (post.z - dealer.z).abs() > 1.);
        }
        layout
            .save(
                &map,
                Draft {
                    revision: Some(layout.editor().revision),
                    sites: Some(saved.clone()),
                },
            )
            .unwrap();
        assert_eq!(load().rows(), saved);
        // An older save with the sentries deliberately removed keeps them
        // removed but gains the new activities. Later removals persist.
        let mut old = serde_json::to_value(&saved).unwrap();
        old[0]["marketStaffed"] = Value::Bool(true);
        std::fs::write(&file, old.to_string()).unwrap();
        let upgraded = load();
        assert!(upgraded.rows().iter().all(|r| r.id != 1110));
        assert!(upgraded.rows().iter().any(|r| r.id == 1114));
        std::fs::write(&file, "[]").unwrap();
        assert!(load().rows().is_empty());
    }

    #[test]
    fn save_checks_revision_and_restores_the_previous_file_on_next_run() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        let mut layout = NpcLayout::with_defaults(&map, directory.path(), &data, &content).unwrap();
        let editor = layout.editor();
        let mut draft = Draft {
            revision: Some(editor.revision.clone()),
            sites: Some(editor.sites.clone()),
        };
        layout.save(&map, draft.clone()).unwrap();
        draft.revision = Some("wrong".to_string());
        assert!(
            layout
                .save(&map, draft)
                .unwrap_err()
                .to_string()
                .contains("Reload")
        );
        let loaded = NpcLayout::with_defaults(&map, directory.path(), &data, &content).unwrap();
        assert_eq!(loaded.rows(), layout.rows());
    }

    #[test]
    fn fresh_city_keeps_non_civic_actors_in_the_editor() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        let layout = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        assert_eq!(layout.rows().iter().filter(|r| r.id < 1000).count(), 13);
        assert!(layout.service(101).is_none());
        assert!(layout.actor(1000).is_none());
        assert!(layout.known_ids().contains(&101));
        assert!(layout.known_ids().contains(&1000));
    }

    #[test]
    fn both_cities_have_reachable_counters_and_workshops() {
        use crate::game::services::pathfinder::MovementPathfinder;
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        let directory = tempfile::tempdir().unwrap();
        for city in ["town", "desert"] {
            let map = NavigationMap::load(&root.join(format!("maps/{city}.nav"))).unwrap();
            let layout = NpcLayout::new(
                &map,
                directory.path(),
                &root.join("../data"),
                &root.join("data"),
            )
            .unwrap();
            let start = map.nearest(map.spawn(), 750, 500);
            let mut finder = MovementPathfinder::new(&map);
            for id in [103, 104].into_iter().chain(109..=117) {
                let actor = layout.packet_actors().iter().find(|a| a.id == id).unwrap();
                let [x, height, z] = actor.approach;
                let goal = Point::new(x, z, height);
                let station = layout.service(id).unwrap();
                assert!(goal.horizontal().distance_squared(station.horizontal()) <= 2450 * 2450);
                let cell = map.surface(goal, 0);
                assert!(cell >= 0, "{city} {id} {goal:?}");
                let path = finder.find_path(&map, start, cell, 100_000);
                assert_eq!(path.last(), Some(&goal), "{city} {id}");
            }
        }
    }

    #[test]
    fn legacy_bank_and_market_follow_the_new_buildings() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        std::fs::write(
            directory.path().join("town-npcs.json"),
            r#"[
            {"id":103,"key":"service_103","x":-13.25,"z":-8.55,"height":0,"yaw":180},
            {"id":104,"key":"service_104","x":32.25,"z":4.25,"height":0,"yaw":-58}
        ]"#,
        )
        .unwrap();
        let layout = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        for id in [103, 104] {
            assert_eq!(layout.service(id), Some(map.services()[&id]));
        }
    }

    #[test]
    fn auctioneer_moves_from_the_old_south_stall_to_the_west_of_the_well() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        std::fs::write(
            directory.path().join("town-npcs.json"),
            r#"[{"id":104,"key":"service_104","x":24.3,"z":5.25,"height":0,"yaw":0}]"#,
        )
        .unwrap();
        let layout = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        assert_eq!(layout.service(104), Some(Point::new(24250, -1500, 0)));
    }

    #[test]
    fn saved_layout_can_opt_into_missing_services_without_losing_edits() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        let mut layout = NpcLayout::with_defaults(&map, directory.path(), &data, &content).unwrap();
        let first = layout.rows().first().cloned().unwrap();
        layout
            .save(
                &map,
                Draft {
                    revision: Some(layout.editor().revision),
                    sites: Some(vec![first]),
                },
            )
            .unwrap();
        let loaded = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        assert_eq!(loaded.rows().len(), 1);
        let mut draft = loaded.editor();
        assert_eq!(draft.city_services.len(), 13);
        draft.sites.extend(draft.city_services);
        let mut loaded = loaded;
        loaded
            .save(
                &map,
                Draft {
                    revision: Some(draft.revision),
                    sites: Some(draft.sites),
                },
            )
            .unwrap();
        let loaded = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        assert_eq!(loaded.rows().len(), 14);
        assert_eq!(loaded.service(103), Some(map.services()[&103]));
        assert!(loaded.service(101).is_some());
        assert!(loaded.known_ids().contains(&1000));
    }
}
