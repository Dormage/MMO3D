//! One versioned NPC layer per region. Service numbers are protocol IDs,
//! never row indices.

use std::collections::{BTreeMap, HashMap};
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
    std::f64::consts::PI,
    -1.02,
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
}

pub struct NpcLayout {
    catalog: BTreeMap<String, String>,
    defaults: HashMap<i32, Row>,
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
        for (key, value) in roster {
            let data = value
                .as_object()
                .ok_or_else(|| invalid("Invalid townsfolk catalog"))?;
            let name = data.get("name").and_then(Value::as_str).unwrap_or("");
            let role = data.get("role").and_then(Value::as_str).unwrap_or("");
            catalog.insert(key, format!("{name} · {role}"));
        }
        let mut defaults: HashMap<i32, Row> = HashMap::new();
        let mut order = Vec::new();
        for (index, name) in NAMES.iter().enumerate() {
            let id = 101 + index as i32;
            if id == 108 {
                continue;
            }
            catalog.insert(
                format!("service_{id}"),
                if id == 101 && map.region() == "ruins2" {
                    "Marra Ninekeys · Black Market".to_string()
                } else {
                    (*name).to_string()
                },
            );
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
                    yaw: if id == 101 && map.region() == "ruins2" {
                        0.0
                    } else {
                        ANGLES[index].to_degrees()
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
        let mut rows: Vec<Row> = if use_defaults {
            order
                .into_iter()
                .map(|id| defaults.get(&id).expect("inserted default").clone())
                .collect()
        } else {
            Vec::new()
        };
        let mut previous = None;
        if file.exists() {
            let text = std::fs::read_to_string(&file)
                .with_context(|| format!("reading {}", file.display()))?;
            previous = Some(text.clone());
            rows = validate_rows(&text, &catalog, &defaults, &map_connected, map)?;
        }
        let version = build(map, rows, &defaults, &map_connected, &catalog)?;
        Ok(Self {
            catalog,
            defaults,
            map_connected,
            file,
            version,
            previous,
        })
    }

    fn approach(map: &NavigationMap, map_connected: &[bool], row: &Row) -> Point {
        let point = row.point();
        for offset in [0, 45, -45, 90, -90, 135, -135, 180] {
            let angle = (row.yaw + offset as f64).to_radians();
            let goal = Point::new(
                point.x + mm(1.65 * angle.sin()),
                point.y + mm(1.65 * angle.cos()),
                point.height,
            );
            let cell = map.nearest(goal, 550, 450);
            if cell >= 0
                && map_connected[cell as usize]
                && map.unique_surface(map.point(cell).horizontal()) == cell
            {
                return map.point(cell);
            }
        }
        let cell = map.nearest(point, 2100, 750);
        if cell < 0 { point } else { map.point(cell) }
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
        let mut ids: std::collections::BTreeSet<i32> = self.defaults.keys().copied().collect();
        for row in &self.version.sites {
            ids.insert(row.id);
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
        Editor {
            revision: self.version.revision.clone(),
            sites: self.version.sites.clone(),
            catalog: self.catalog.clone(),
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
        let next = build(
            map,
            rows,
            &self.defaults,
            &self.map_connected,
            &self.catalog,
        )?;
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
        let json = serde_json::to_string(&next.sites)?;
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

fn validate_rows(
    text: &str,
    catalog: &BTreeMap<String, String>,
    defaults: &HashMap<i32, Row>,
    connected: &[bool],
    map: &NavigationMap,
) -> anyhow::Result<Vec<Row>> {
    let rows: Vec<Row> = serde_json::from_str(text).context("Invalid NPC file")?;
    validate_rows_value(rows, catalog, defaults, connected, map)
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
        if !unchanged {
            let cell = map.surface(point, 0);
            if cell < 0
                || connected.get(cell as usize).copied() != Some(true)
                || map.point(cell) != point
                || map.unique_surface(point.horizontal()) != cell
            {
                bail!("Place NPCs on unambiguous walkable ground.");
            }
        }
        for other in &out {
            let other_point = other.point();
            if point
                .horizontal()
                .distance_squared(other_point.horizontal())
                < 1_000_000
                && (point.height - other_point.height).abs() < 2000
            {
                bail!("Keep NPCs at least 1 m apart.");
            }
        }
        out.push(row);
    }
    Ok(out)
}

fn build(
    map: &NavigationMap,
    rows: Vec<Row>,
    _defaults: &HashMap<i32, Row>,
    connected: &[bool],
    _catalog: &BTreeMap<String, String>,
) -> anyhow::Result<Version> {
    let mut services = HashMap::new();
    let mut actors = HashMap::new();
    let mut packet_actors = Vec::with_capacity(rows.len());
    for row in &rows {
        let point = row.point();
        if row.id < 1000 {
            services.insert(row.id, point);
        }
        actors.insert(row.id, point);
        let target = NpcLayout::approach(map, connected, row);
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
    })
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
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
    fn editor_only_layout_keeps_known_ids_without_placing_them() {
        let (map, data, content) = paths();
        let directory = tempfile::tempdir().unwrap();
        let layout = NpcLayout::new(&map, directory.path(), &data, &content).unwrap();
        assert!(layout.rows().is_empty());
        assert!(layout.service(101).is_none());
        assert!(layout.actor(1000).is_none());
        assert!(layout.known_ids().contains(&101));
        assert!(layout.known_ids().contains(&1000));
    }

    #[test]
    fn saved_npc_file_supplies_the_only_active_rows() {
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
        assert!(loaded.service(101).is_some());
        assert!(loaded.known_ids().contains(&1000));
    }
}
