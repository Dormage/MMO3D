//! Immutable server geography loaded from the Godot navigation export.
//!
//! Horizontal X/Y are Godot X/Z. Height is Godot Y. All positions are in
//! thousandths of a gameplay unit. A surface id is valid only for its bake.

use std::collections::{BTreeMap, VecDeque};
use std::path::Path;

use anyhow::{Context, bail};
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::game::models::position::{TILE_SCALE, WorldPosition};

const MAGIC: i32 = 0x4e415631;
const STEP: i32 = TILE_SCALE / 2;
const DX: [i32; 4] = [1, -1, 0, 0];
const DY: [i32; 4] = [0, 0, 1, -1];

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Point {
    pub x: i32,
    pub y: i32,
    pub height: i32,
}

#[derive(Serialize)]
struct PointJson {
    horizontal: WorldPosition,
    height: i32,
}

#[derive(Deserialize)]
struct PointInput {
    horizontal: WorldPosition,
    height: i32,
}

impl Serialize for Point {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        PointJson {
            horizontal: self.horizontal(),
            height: self.height,
        }
        .serialize(serializer)
    }
}

impl<'de> Deserialize<'de> for Point {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let point = PointInput::deserialize(deserializer)?;
        Ok(Self::new(
            point.horizontal.x,
            point.horizontal.y,
            point.height,
        ))
    }
}

impl Point {
    pub fn new(x: i32, y: i32, height: i32) -> Self {
        Self { x, y, height }
    }

    pub fn horizontal(self) -> WorldPosition {
        WorldPosition::new(self.x, self.y)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Portal {
    pub position: Point,
    pub approach: Point,
}

#[derive(Debug, Clone)]
struct Node {
    x: i32,
    y: i32,
    height: i32,
    edges: [i32; 4],
    next: i32,
}

pub struct NavigationMap {
    region: String,
    spawn: Point,
    services: BTreeMap<i32, Point>,
    nodes: Vec<Node>,
    head: Vec<i32>,
    left: i32,
    bottom: i32,
    width: i32,
    rows: i32,
}

struct Reader<'a> {
    data: &'a [u8],
    position: usize,
}

impl<'a> Reader<'a> {
    fn new(data: &'a [u8]) -> Self {
        Self { data, position: 0 }
    }

    fn take(&mut self, count: usize) -> Option<&'a [u8]> {
        let end = self.position.checked_add(count)?;
        let slice = self.data.get(self.position..end)?;
        self.position = end;
        Some(slice)
    }

    fn i32(&mut self) -> Option<i32> {
        let bytes = self.take(4)?;
        Some(i32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]))
    }

    fn u8(&mut self) -> Option<u8> {
        Some(self.take(1)?[0])
    }

    fn remaining(&self) -> usize {
        self.data.len().saturating_sub(self.position)
    }
}

fn invalid() -> anyhow::Error {
    anyhow::anyhow!("Invalid navigation map")
}

fn require(valid: bool, error: &str) -> anyhow::Result<()> {
    if valid { Ok(()) } else { bail!("{error}") }
}

fn read_point(reader: &mut Reader<'_>) -> anyhow::Result<Point> {
    Ok(Point::new(
        reader.i32().ok_or_else(invalid)?,
        reader.i32().ok_or_else(invalid)?,
        reader.i32().ok_or_else(invalid)?,
    ))
}

impl NavigationMap {
    pub fn load(file: &Path) -> anyhow::Result<Self> {
        let bytes = std::fs::read(file)
            .with_context(|| format!("reading navigation map {}", file.display()))?;
        Self::parse(&bytes).with_context(|| format!("parsing navigation map {}", file.display()))
    }

    fn parse(data: &[u8]) -> anyhow::Result<Self> {
        let mut reader = Reader::new(data);
        require(reader.i32() == Some(MAGIC), "Invalid navigation map")?;
        let length = reader.i32().ok_or_else(invalid)?;
        require((1..=64).contains(&length), "Invalid navigation map")?;
        let name_bytes = reader.take(length as usize).ok_or_else(invalid)?;
        let region = std::str::from_utf8(name_bytes)
            .map_err(|_| invalid())?
            .to_ascii_lowercase();
        require(
            region
                .matches(|c: char| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')
                .count()
                == region.len()
                && !region.is_empty(),
            "Invalid navigation map",
        )?;
        require(reader.i32() == Some(STEP), "Invalid navigation map")?;
        let spawn = read_point(&mut reader)?;
        let count = reader.i32().ok_or_else(invalid)?;
        require((0..=1024).contains(&count), "Invalid navigation map")?;
        let mut services = BTreeMap::new();
        for _ in 0..count {
            let id = reader.i32().ok_or_else(invalid)?;
            let point = read_point(&mut reader)?;
            require(
                services.insert(id, point).is_none(),
                "Invalid navigation map",
            )?;
        }
        let n = reader.i32().ok_or_else(invalid)?;
        require((1..=1_000_000).contains(&n), "Invalid navigation map")?;
        let n = n as usize;
        let mut nodes = Vec::with_capacity(n);
        let mut min_x = i32::MAX;
        let mut min_y = i32::MAX;
        let mut max_x = i32::MIN;
        let mut max_y = i32::MIN;
        for _ in 0..n {
            let x = reader.i32().ok_or_else(invalid)?;
            let y = reader.i32().ok_or_else(invalid)?;
            let height = reader.i32().ok_or_else(invalid)?;
            require(
                (x as i64).abs() <= 100_000
                    && (y as i64).abs() <= 100_000
                    && (height as i64).abs() <= 10_000_000,
                "Invalid navigation map",
            )?;
            min_x = min_x.min(x);
            min_y = min_y.min(y);
            max_x = max_x.max(x);
            max_y = max_y.max(y);
            let mut edges = [-1; 4];
            for edge in &mut edges {
                *edge = reader.i32().ok_or_else(invalid)?;
            }
            nodes.push(Node {
                x,
                y,
                height,
                edges,
                next: -1,
            });
        }
        let left = min_x;
        let bottom = min_y;
        let width = max_x
            .checked_sub(left)
            .and_then(|value| value.checked_add(1))
            .ok_or_else(invalid)?;
        let rows = max_y
            .checked_sub(bottom)
            .and_then(|value| value.checked_add(1))
            .ok_or_else(invalid)?;
        require(
            (width as i64) * (rows as i64) <= 4_000_000,
            "Invalid navigation map",
        )?;
        let cells = (width as i64 * rows as i64) as usize;
        let mut head = vec![-1; cells];
        for i in 0..n {
            let cell =
                ((nodes[i].y - bottom) as i64 * width as i64 + (nodes[i].x - left) as i64) as usize;
            let mut layers = 0;
            let mut j = head[cell];
            while j != -1 {
                require(
                    nodes[i].height != nodes[j as usize].height,
                    "Invalid navigation map",
                )?;
                layers += 1;
                require(layers < 32, "Invalid navigation map")?;
                j = nodes[j as usize].next;
            }
            nodes[i].next = head[cell];
            head[cell] = i as i32;
            for d in 0..4 {
                let j = nodes[i].edges[d];
                if j == -1 {
                    continue;
                }
                require(
                    j >= 0
                        && (j as usize) < n
                        && nodes[j as usize].x == nodes[i].x + DX[d]
                        && nodes[j as usize].y == nodes[i].y + DY[d]
                        && (nodes[i].height - nodes[j as usize].height).abs() <= 500
                        && nodes[j as usize].edges[d ^ 1] == i as i32,
                    "Invalid navigation map",
                )?;
            }
        }
        let links = reader.i32().ok_or_else(invalid)?;
        require((0..=4096).contains(&links), "Invalid navigation map")?;
        for _ in 0..links {
            read_point(&mut reader)?;
            read_point(&mut reader)?;
            require(
                reader.u8().ok_or_else(invalid)? <= 1,
                "Invalid navigation map",
            )?;
        }
        require(reader.remaining() == 0, "Invalid navigation map")?;
        let map = Self {
            region,
            spawn,
            services,
            nodes,
            head,
            left,
            bottom,
            width,
            rows,
        };
        require(map.nearest(spawn, 750, 500) >= 0, "Invalid navigation map")?;
        Ok(map)
    }

    pub fn region(&self) -> &str {
        &self.region
    }

    pub fn spawn(&self) -> Point {
        self.spawn
    }

    pub fn services(&self) -> &BTreeMap<i32, Point> {
        &self.services
    }

    pub fn size(&self) -> usize {
        self.nodes.len()
    }

    pub fn point(&self, id: i32) -> Point {
        let node = &self.nodes[id as usize];
        Point::new(
            node.x * STEP + STEP / 2,
            node.y * STEP + STEP / 2,
            node.height,
        )
    }

    pub(crate) fn column(&self, id: i32) -> i32 {
        self.nodes[id as usize].x
    }

    pub(crate) fn row(&self, id: i32) -> i32 {
        self.nodes[id as usize].y
    }

    fn first(&self, cx: i32, cy: i32) -> i32 {
        if cx < self.left
            || cy < self.bottom
            || cx >= self.left + self.width
            || cy >= self.bottom + self.rows
        {
            return -1;
        }
        self.head
            [((cy - self.bottom) as i64 * self.width as i64 + (cx - self.left) as i64) as usize]
    }

    /// Exact horizontal cell. Reject ambiguous floors instead of guessing.
    pub fn surface(&self, point: Point, tolerance: i32) -> i32 {
        let first = self.first(point.x.div_euclid(STEP), point.y.div_euclid(STEP));
        let mut result = -1;
        let mut i = first;
        while i >= 0 {
            let node = &self.nodes[i as usize];
            if (node.height as i64 - point.height as i64).abs() <= tolerance as i64 {
                if result != -1 {
                    return -1;
                }
                result = i;
            }
            i = node.next;
        }
        result
    }

    /// A horizontal request alone cannot select between stacked floors.
    pub fn unique_surface(&self, point: WorldPosition) -> i32 {
        let id = self.first(point.x.div_euclid(STEP), point.y.div_euclid(STEP));
        if id >= 0 && self.nodes[id as usize].next < 0 {
            id
        } else {
            -1
        }
    }

    /// Allow island clicks at the eroded grass edge to land on an adjacent cell.
    pub fn click_surface(&self, point: WorldPosition) -> i32 {
        let cx = point.x.div_euclid(STEP);
        let cy = point.y.div_euclid(STEP);
        let exact = self.first(cx, cy);
        if exact >= 0 || self.region != "island" {
            return self.unique_surface(point);
        }
        let mut best = 700_i64 * 700;
        let mut goal = -1;
        for x in (cx - 1)..=(cx + 1) {
            for y in (cy - 1)..=(cy + 1) {
                let id = self.first(x, y);
                if id < 0 || self.nodes[id as usize].next >= 0 {
                    continue;
                }
                let distance = point.distance_squared(self.point(id).horizontal());
                if distance <= best {
                    best = distance;
                    goal = id;
                }
            }
        }
        goal
    }

    /// Only project empty cells. Never choose between overlapping floors.
    pub fn terrain_click(&self, point: Point) -> i32 {
        let cx = point.x.div_euclid(STEP);
        let cy = point.y.div_euclid(STEP);
        if self.first(cx, cy) >= 0 {
            return self.unique_surface(point.horizontal());
        }
        let candidate = self.nearest(point, 700, 600);
        if candidate < 0 {
            return -1;
        }
        self.unique_surface(self.point(candidate).horizontal())
    }

    /// Bounded projection for known spawn and interaction anchors.
    pub fn nearest(&self, point: Point, radius: i32, tolerance: i32) -> i32 {
        assert!((0..=5000).contains(&radius));
        assert!(tolerance >= 0);
        let cx = point.x.div_euclid(STEP);
        let cy = point.y.div_euclid(STEP);
        let r = radius / STEP + 1;
        let mut result = -1;
        let mut best = i64::MAX;
        for u in (cx - r)..=(cx + r) {
            for v in (cy - r)..=(cy + r) {
                let mut i = self.first(u, v);
                while i >= 0 {
                    let node = &self.nodes[i as usize];
                    let dh = node.height as i64 - point.height as i64;
                    if dh.abs() <= tolerance as i64 {
                        let distance = point
                            .horizontal()
                            .distance_squared(self.point(i).horizontal());
                        if distance <= radius as i64 * radius as i64 && distance + dh * dh < best {
                            best = distance + dh * dh;
                            result = i;
                        }
                    }
                    i = node.next;
                }
            }
        }
        result
    }

    /// Find a clickable surface on the spawn side of walls and narrow gaps.
    pub fn portal(&self) -> Option<Portal> {
        let marker = *self.services.get(&108)?;
        let start = self.nearest(self.spawn, 750, 500);
        if start < 0 {
            return None;
        }
        let mut seen = vec![false; self.size()];
        let mut queue = VecDeque::new();
        queue.push_back(start);
        seen[start as usize] = true;
        let mut best = None;
        let mut distance = i64::MAX;
        while let Some(index) = queue.pop_front() {
            let point = self.point(index);
            if point.horizontal().distance_squared(self.spawn.horizontal()) > 15_000_i64 * 15_000 {
                continue;
            }
            let rise = point.height as i64 - marker.height as i64;
            let score = point.horizontal().distance_squared(marker.horizontal()) + rise * rise;
            if score < distance
                && rise.abs() <= 500
                && self.unique_surface(point.horizontal()) == index
            {
                best = Some(point);
                distance = score;
            }
            for d in 0..4 {
                let next = self.neighbor(index, d);
                if next >= 0 && !seen[next as usize] {
                    queue.push_back(next);
                    seen[next as usize] = true;
                }
            }
        }
        match best {
            Some(approach) if distance <= 2300_i64 * 2300 => Some(Portal {
                position: marker,
                approach,
            }),
            _ => None,
        }
    }

    /// Diagonals require both orthogonal routes to end on the same layer.
    pub(crate) fn neighbor(&self, id: i32, direction: i32) -> i32 {
        let Some(node) = self.nodes.get(id as usize) else {
            return -1;
        };
        if direction < 4 {
            return node.edges[direction as usize];
        }
        let a = (direction - 4) / 2;
        let b = 2 + (direction & 1);
        let u = node.edges[a as usize];
        let v = node.edges[b as usize];
        if u < 0 || v < 0 {
            return -1;
        }
        let destination = self.nodes[u as usize].edges[b as usize];
        if destination >= 0
            && destination == self.nodes[v as usize].edges[a as usize]
            && (self.nodes[destination as usize].height - node.height).abs() <= 500
        {
            destination
        } else {
            -1
        }
    }

    /// Only cells in the player's connected component qualify for spawn pools.
    pub fn reachable_ground(&self) -> Vec<Point> {
        self.connected_ground(true)
    }

    pub fn cell_millimetres(&self) -> i32 {
        STEP
    }

    /// Include narrow paths and every reachable bridge level for the map inspector.
    pub fn walkable_surfaces(&self) -> Vec<Point> {
        self.connected_ground(false)
    }

    fn connected_ground(&self, require_spawn_clearance: bool) -> Vec<Point> {
        let start = self.nearest(self.spawn, 750, 500);
        if start < 0 {
            return Vec::new();
        }
        let mut cells = Vec::new();
        let mut seen = vec![false; self.size()];
        let mut queue = VecDeque::new();
        queue.push_back(start);
        seen[start as usize] = true;
        while let Some(id) = queue.pop_front() {
            let point = self.point(id);
            let mut clear = true;
            for d in 0..4 {
                let next = self.neighbor(id, d);
                if next < 0 {
                    clear = false;
                } else if !seen[next as usize] {
                    queue.push_back(next);
                    seen[next as usize] = true;
                }
            }
            if !require_spawn_clearance || (clear && self.unique_surface(point.horizontal()) == id)
            {
                cells.push(point);
            }
        }
        cells
    }

    pub fn can_step(&self, from: i32, to: i32) -> bool {
        if from < 0 || to < 0 || from as usize >= self.size() || to as usize >= self.size() {
            return false;
        }
        (0..8).any(|d| self.neighbor(from, d) == to)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::game::services::pathfinder::MovementPathfinder;

    fn maps_dir() -> std::path::PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../server/maps")
    }

    fn load(region: &str) -> NavigationMap {
        NavigationMap::load(&maps_dir().join(format!("{region}.nav"))).unwrap()
    }

    #[test]
    fn loads_town_and_finds_a_spawn_route() {
        let map = load("town");
        assert_eq!(map.region(), "town");
        assert!(map.size() > 1_000);
        assert!(map.nearest(map.spawn(), 750, 500) >= 0);
        let portal = map.portal().expect("town portal");
        assert_eq!(portal.position, map.services()[&108]);
        let start = map.nearest(map.spawn(), 750, 500);
        let goal = map.surface(portal.approach, 0);
        let mut finder = MovementPathfinder::new(&map);
        let path = finder.find_path(&map, start, goal, 100_000);
        assert!(!path.is_empty());
        assert_eq!(path.first().copied(), Some(map.point(start)));
        assert_eq!(path.last().copied(), Some(map.point(goal)));
    }

    #[test]
    fn island_click_projects_empty_edge_cells() {
        let map = load("island");
        let start = map.point(map.nearest(map.spawn(), 750, 500));
        assert!(map.unique_surface(start.horizontal()) >= 0);
        assert!(map.terrain_click(start) >= 0);
    }

    #[test]
    fn every_region_loads_and_has_a_portal() {
        for region in crate::content::regions::ALL {
            let map = load(region);
            assert_eq!(map.region(), region);
            assert!(map.portal().is_some(), "{region} portal");
            assert!(!map.reachable_ground().is_empty(), "{region} ground");
        }
    }
}
