//! Immutable server geography loaded from the Godot navigation export.
//!
//! Horizontal X/Y are Godot X/Z. Height is Godot Y. All positions are in
//! thousandths of a gameplay unit. A surface id is valid only for its bake.

use std::collections::{BTreeMap, VecDeque};
use std::path::Path;

use anyhow::{Context, bail};
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::game::models::position::{TILE_SCALE, WorldPosition, java_round};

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
    swept_diagonals: u8,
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
    /// Cells under the stations of the current NPC layout. Empty when none.
    blocked: Vec<bool>,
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
                swept_diagonals: 0,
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
        let mut map = Self {
            region,
            spawn,
            services,
            nodes,
            head,
            left,
            bottom,
            width,
            rows,
            blocked: Vec::new(),
        };
        let links = reader.i32().ok_or_else(invalid)?;
        require(
            (0..=2 * n as i32 + 4096).contains(&links),
            "Invalid navigation map",
        )?;
        for _ in 0..links {
            let from = read_point(&mut reader)?;
            let to = read_point(&mut reader)?;
            let both = reader.u8().ok_or_else(invalid)?;
            require(both <= 1, "Invalid navigation map")?;
            // Older bakes store arbitrary Recast links, sometimes crossing
            // walls. Only accept centre-to-centre, single-step diagonals.
            if both == 1
                && from.x.abs_diff(to.x) == STEP as u32
                && from.y.abs_diff(to.y) == STEP as u32
                && from.height.abs_diff(to.height) <= 500
            {
                let a = map.surface(from, 0);
                let b = map.surface(to, 0);
                if a >= 0
                    && b >= 0
                    && map.point(a) == from
                    && map.point(b) == to
                    && map.unique_surface(from.horizontal()) == a
                    && map.unique_surface(to.horizontal()) == b
                {
                    let bit = 2 * u8::from(to.x < from.x) + u8::from(to.y < from.y);
                    map.nodes[a as usize].swept_diagonals |= 1 << bit;
                    map.nodes[b as usize].swept_diagonals |= 1 << (bit ^ 3);
                }
            }
        }
        require(reader.remaining() == 0, "Invalid navigation map")?;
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

    /// Stations can move at any time, so they block cells here and are not
    /// part of the baked geometry.
    pub fn set_blocked(&mut self, blocked: Vec<bool>) {
        assert!(blocked.is_empty() || blocked.len() == self.size());
        self.blocked = blocked;
    }

    pub fn is_blocked(&self, id: i32) -> bool {
        self.blocked.get(id as usize).copied().unwrap_or(false)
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
            let id = self.unique_surface(point);
            return if self.is_blocked(id) { -1 } else { id };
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
        let exact = self.first(cx, cy);
        if exact >= 0 && !self.is_blocked(exact) {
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
        self.nearest_where(point, radius, tolerance, |id| !self.is_blocked(id))
    }

    pub fn nearest_where(
        &self,
        point: Point,
        radius: i32,
        tolerance: i32,
        accept: impl Fn(i32) -> bool,
    ) -> i32 {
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
                        if distance <= radius as i64 * radius as i64
                            && distance + dh * dh < best
                            && accept(i)
                        {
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
        let mut rank = (true, i64::MAX);
        while let Some(index) = queue.pop_front() {
            let point = self.point(index);
            if point.horizontal().distance_squared(self.spawn.horizontal()) > 15_000_i64 * 15_000 {
                continue;
            }
            let rise = point.height as i64 - marker.height as i64;
            let score = point.horizontal().distance_squared(marker.horizontal()) + rise * rise;
            if score <= 2300_i64 * 2300
                && rise.abs() <= 500
                && self.unique_surface(point.horizontal()) == index
            {
                // A closer cell behind the gate can require circling it.
                // Prefer a clear approach from spawn within interaction range.
                let candidate = (!clear_segment(self, self.point(start), point), score);
                if candidate < rank {
                    best = Some(point);
                    rank = candidate;
                }
            }
            for d in 0..4 {
                let next = self.neighbor(index, d);
                if next >= 0 && !seen[next as usize] {
                    queue.push_back(next);
                    seen[next as usize] = true;
                }
            }
        }
        best.map(|approach| Portal {
            position: marker,
            approach,
        })
    }

    /// Diagonals need either a baked capsule sweep or two orthogonal routes to the same layer.
    /// Someone already standing where a station was placed can still walk out.
    pub(crate) fn neighbor(&self, id: i32, direction: i32) -> i32 {
        let next = self.baked_neighbor(id, direction);
        if next < 0 || self.blocked.is_empty() || self.is_blocked(id) {
            return next;
        }
        let corner = direction >= 4 && {
            let (a, b) = (self.point(id), self.point(next));
            [
                Point::new(a.x, b.y, a.height),
                Point::new(b.x, a.y, a.height),
            ]
            .into_iter()
            .any(|side| self.is_blocked(self.surface(side, 500)))
        };
        if corner || self.is_blocked(next) {
            -1
        } else {
            next
        }
    }

    fn baked_neighbor(&self, id: i32, direction: i32) -> i32 {
        let Some(node) = self.nodes.get(id as usize) else {
            return -1;
        };
        if direction < 4 {
            return node.edges[direction as usize];
        }
        let a = (direction - 4) / 2;
        let b = 2 + (direction & 1);
        if node.swept_diagonals & (1 << (direction - 4)) != 0 {
            return self.first(node.x + DX[a as usize], node.y + DY[b as usize]);
        }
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
    /// Ground under a station counts too, so the station can be moved a little.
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
                let next = if require_spawn_clearance {
                    self.neighbor(id, d)
                } else {
                    self.baked_neighbor(id, d)
                };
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

    /// Trace a player segment through every cell boundary, including brief
    /// crossings missed by fixed-distance samples. The destination is a baked
    /// center, but a new click can start between centers. Never infer a link
    /// from occupancy alone: adjacent cells may be separated by a wall.
    pub fn can_walk_segment(&self, from: Point, to: Point) -> bool {
        let mut cell = self.surface(from, STEP / 2);
        let goal = self.surface(to, 0);
        if cell < 0 || goal < 0 || self.point(goal) != to || self.is_blocked(goal) {
            return false;
        }
        // Keep explicitly swept single steps, including narrow diagonals.
        if self.point(cell) == from && self.can_step(cell, goal) {
            return true;
        }
        if self.is_blocked(cell) {
            return false;
        }
        let dx = i64::from(to.x) - i64::from(from.x);
        let dy = i64::from(to.y) - i64::from(from.y);
        let x_dir = if dx > 0 { 0 } else { 1 };
        let y_dir = if dy > 0 { 2 } else { 3 };
        let boundary = |v: i32, delta: i64| {
            let offset = v.rem_euclid(STEP);
            i64::from(if delta > 0 { STEP - offset } else { offset })
        };
        let mut x = boundary(from.x, dx);
        let mut y = boundary(from.y, dy);
        let mut previous = None;
        while cell != goal {
            // Compare x/|dx| and y/|dy| exactly, even at grid corners.
            let cross_x = dy == 0 || (dx != 0 && x * dy.abs() <= y * dx.abs());
            let cross_y = dx == 0 || (dy != 0 && y * dx.abs() <= x * dy.abs());
            let (distance, extent) = if cross_x {
                (x, dx.abs())
            } else {
                (y, dy.abs())
            };
            if distance > extent {
                return false;
            }
            let next = if cross_x && cross_y {
                // Both sides must connect to the same floor at a corner.
                let a = self.neighbor(cell, x_dir);
                let b = self.neighbor(cell, y_dir);
                if a < 0 || b < 0 || self.neighbor(a, y_dir) != self.neighbor(b, x_dir) {
                    return false;
                }
                previous = None;
                self.neighbor(a, y_dir)
            } else {
                let dir = if cross_x { x_dir } else { y_dir };
                let next = self.neighbor(cell, dir);
                // At a bend in the grid traversal require clearance on the
                // other side too. Otherwise the line can shave a blocked corner.
                if let Some((before, last)) = previous
                    && last != dir
                {
                    let side = self.neighbor(before, dir);
                    if side < 0 || self.neighbor(side, last) != next {
                        return false;
                    }
                }
                previous = Some((cell, dir));
                next
            };
            if next < 0 {
                return false;
            }
            // Linear height interpolation must follow the floor on both
            // sides of each crossing. Retain waypoints at crests and dips.
            let height = from.height as f64
                + (to.height - from.height) as f64 * distance as f64 / extent as f64;
            for id in [cell, next] {
                if (self.point(id).height as f64 - height).abs() > (STEP / 2) as f64 {
                    return false;
                }
            }
            cell = next;
            if cross_x {
                x += i64::from(STEP);
            }
            if cross_y {
                y += i64::from(STEP);
            }
        }
        true
    }

    pub fn can_step(&self, from: i32, to: i32) -> bool {
        if from < 0 || to < 0 || from as usize >= self.size() || to as usize >= self.size() {
            return false;
        }
        (0..8).any(|d| self.neighbor(from, d) == to)
    }
}

pub(crate) fn clear_segment(map: &NavigationMap, start: Point, anchor: Point) -> bool {
    let mut a = map.surface(start, 0);
    let b = map.surface(anchor, 0);
    if a < 0 || b < 0 {
        return false;
    }
    // Walk the straight segment through the exported collision grid.
    let steps = (anchor.x - start.x).abs().max((anchor.y - start.y).abs()) / 500;
    for i in 1..=steps {
        let t = i as f64 / steps as f64;
        let sample = Point::new(
            java_round(start.x as f64 + t * (anchor.x - start.x) as f64) as i32,
            java_round(start.y as f64 + t * (anchor.y - start.y) as f64) as i32,
            java_round(start.height as f64 + t * (anchor.height - start.height) as f64) as i32,
        );
        let next = map.surface(sample, 450);
        if !map.can_step(a, next) {
            return false;
        }
        a = next;
    }
    a == b
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::game::services::pathfinder::MovementPathfinder;

    fn maps_dir() -> std::path::PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("maps")
    }

    fn load(region: &str) -> NavigationMap {
        NavigationMap::load(&maps_dir().join(format!("{region}.nav"))).unwrap()
    }

    #[test]
    fn walk_shortcut_respects_walls_and_changes_in_elevation() {
        let mut map = load("town");
        let from = map.point(map.unique_surface(WorldPosition::new(250, 4250)));
        let to = map.point(map.unique_surface(WorldPosition::new(3250, 4250)));
        assert!(map.can_walk_segment(from, to));
        let mid = map.unique_surface(WorldPosition::new(1750, 4250)) as usize;
        let floor = map.nodes[mid].height;
        map.nodes[mid].height += 400;
        assert!(!map.can_walk_segment(from, to));
        map.nodes[mid].height = floor;
        let east = map.nodes[mid].edges[0] as usize;
        map.nodes[mid].edges[0] = -1;
        map.nodes[east].edges[1] = -1;
        assert!(!map.can_walk_segment(from, to));
        assert!(!map.can_walk_segment(to, from));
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
