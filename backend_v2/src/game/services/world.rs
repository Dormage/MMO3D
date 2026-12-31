//! In-memory players, owned by the simulation loop.

use std::cell::RefCell;
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};

use anyhow::{Context, bail};
use indexmap::IndexMap;

use crate::game::models::movement::{
    Location, MovementAdvanceResult, MovementOwner, MovementState, advance as advance_movement,
};
use crate::game::models::nav::{NavigationMap, Point, Portal, clear_segment};
use crate::game::models::npc::{Draft, Editor, NpcLayout};
use crate::game::models::position::WorldPosition;
use crate::game::models::safe_zone::{SafeDraft, SafeLayout, SafeZone};
use crate::game::models::teleport::{Gate, TeleportDraft, Teleports};
use crate::game::models::world_edit::WorldEditError;
use crate::game::services::movement::MovementPlanner;

pub const PLAYER_SPEED: i32 = 4;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WorldResult {
    Spawned,
    Accepted,
    Stopped,
    UnknownPlayer,
    InvalidSpawn,
    Rejected,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Snapshot {
    pub id: i64,
    pub region: String,
    pub position: Point,
    pub owner: MovementOwner,
    pub sequence: u64,
    pub last_update_tick: i64,
    pub moving: bool,
    pub last_direction: (i32, i32),
}

struct Player {
    region: String,
    movement: MovementState,
}

impl Player {
    fn snapshot(&self, id: i64) -> Snapshot {
        Snapshot {
            id,
            region: self.region.clone(),
            position: self.movement.position(),
            owner: self.movement.owner(),
            sequence: self.movement.movement_sequence(),
            last_update_tick: self.movement.last_movement_update_tick(),
            moving: self.movement.is_moving(),
            last_direction: self.movement.last_direction(),
        }
    }
}

pub struct World {
    maps: HashMap<String, NavigationMap>,
    #[allow(dead_code)] // Used by lazy arena loading in enter_court.
    maps_dir: PathBuf,
    gates: HashMap<String, Portal>,
    teleports: Teleports,
    planners: HashMap<String, MovementPlanner>,
    /// In the order they joined, so every tick handles them the same way.
    players: IndexMap<i64, Player>,
    npcs: HashMap<String, NpcLayout>,
    safe: HashMap<String, SafeLayout>,
}

impl World {
    pub fn new(maps: HashMap<String, NavigationMap>, maps_dir: PathBuf) -> anyhow::Result<Self> {
        let mut planners = HashMap::new();
        let mut gates = HashMap::new();
        for (id, map) in &maps {
            planners.insert(id.clone(), MovementPlanner::new(map));
            if map.services().contains_key(&108) {
                let portal = map
                    .portal()
                    .ok_or_else(|| anyhow::anyhow!("No reachable gate in {id}"))?;
                gates.insert(id.clone(), portal);
            }
        }
        let teleports = Teleports::new(&gates, crate::content::road_portals::load()?);
        Ok(Self {
            maps,
            maps_dir,
            gates,
            teleports,
            planners,
            players: IndexMap::new(),
            npcs: HashMap::new(),
            safe: HashMap::new(),
        })
    }

    pub fn load_regions(maps_dir: &Path, regions: &[&str]) -> anyhow::Result<Self> {
        let mut maps = HashMap::new();
        for region in regions {
            let path = maps_dir.join(format!("{region}.nav"));
            let map = NavigationMap::load(&path)
                .with_context(|| format!("loading {}", path.display()))?;
            maps.insert((*region).to_string(), map);
        }
        Self::new(maps, maps_dir.to_path_buf())
    }

    pub(crate) fn ensure_arena(&mut self) -> anyhow::Result<()> {
        if !self.maps.contains_key("arena") {
            let path = self.maps_dir.join("arena.nav");
            let map = NavigationMap::load(&path)
                .with_context(|| format!("loading {}", path.display()))?;
            self.planners
                .insert("arena".to_string(), MovementPlanner::new(&map));
            self.maps.insert("arena".to_string(), map);
        }
        Ok(())
    }

    pub(crate) fn enter_court(&mut self, id: i64, place: (i32, i32)) -> anyhow::Result<()> {
        self.ensure_arena()?;
        let grid = self.maps.get("arena").expect("arena loaded above");
        let (side, aside) = place;
        let spot = Point::new(side * 250 + aside, side * 20_250, 0);
        let cell = grid.nearest(spot, 750, 500);
        if cell < 0 {
            bail!("No arena spawn");
        }
        let point = grid.point(cell);
        self.replace_player(
            id,
            Player {
                region: "arena".to_string(),
                movement: MovementState::new(point, PLAYER_SPEED)?,
            },
        );
        Ok(())
    }

    pub fn map(&self, region: &str) -> Option<&NavigationMap> {
        self.maps.get(region)
    }

    pub(crate) fn spawn(&mut self, id: i64, region: &str) -> WorldResult {
        if id <= 0 || !self.maps.contains_key(region) || self.player(id).is_some() {
            return WorldResult::InvalidSpawn;
        }
        let map = self.maps.get(region).expect("map checked above");
        let cell = map.nearest(map.spawn(), 750, 500);
        if cell < 0 {
            return WorldResult::InvalidSpawn;
        }
        let point = map.point(cell);
        match MovementState::new(point, PLAYER_SPEED) {
            Ok(movement) => {
                self.replace_player(
                    id,
                    Player {
                        region: region.to_string(),
                        movement,
                    },
                );
                WorldResult::Spawned
            }
            Err(_) => WorldResult::InvalidSpawn,
        }
    }

    pub fn location(&self, id: i64) -> Option<Location> {
        self.player(id).map(|player| player.movement.location())
    }

    pub(crate) fn restore(
        &mut self,
        id: i64,
        region: &str,
        location: Option<Location>,
    ) -> WorldResult {
        let result = self.spawn(id, region);
        let Some(location) = location else {
            return result;
        };
        if result != WorldResult::Spawned {
            return result;
        }
        let map = self.maps.get(region).expect("spawn checked map");
        // Revalidate both ends after a rebake. Never resume an old destination.
        let start = map.surface(location.start, 250);
        let end = map.surface(location.end, 250);
        if start < 0 {
            return result;
        }
        let Ok(mut state) = MovementState::new(map.point(start), PLAYER_SPEED) else {
            return result;
        };
        if end >= 0 && location.progress > 0 && map.can_walk_segment(location.start, map.point(end))
        {
            state = MovementState::new(location.start, PLAYER_SPEED).expect("valid player speed");
            state.restore_edge(map.point(end), location.progress);
        } else if map.can_step(start, end) {
            state.restore_edge(map.point(end), location.progress);
        }
        self.replace_player(
            id,
            Player {
                region: region.to_string(),
                movement: state,
            },
        );
        result
    }

    pub fn portal(&self, region: &str) -> Option<Point> {
        self.gates.get(region).map(|portal| portal.position)
    }

    pub fn approach(&self, region: &str) -> Option<Point> {
        self.gates.get(region).map(|portal| portal.approach)
    }

    /// The teleport within reach that leads to `destination`, and its other end.
    fn road_at(&self, origin: &str, destination: &str, from: Point) -> Option<(&Gate, &Gate)> {
        self.teleports.routes().find(|(gate, end)| {
            gate.region == origin
                && end.region == destination
                && distance_squared(from, gate.site()) <= 2450_i64 * 2450
        })
    }

    /// Validate and save on the simulation thread before exposing the new
    /// region to peers.
    pub(crate) fn teleport(
        &mut self,
        id: i64,
        origin: &str,
        destination: &str,
        save: impl FnOnce(String, String, Point) -> anyhow::Result<()>,
    ) -> anyhow::Result<bool> {
        let Some(player) = self.player(id) else {
            return Ok(false);
        };
        if player.region != origin {
            return Ok(false);
        }
        let road = self
            .road_at(origin, destination, player.movement.position())
            .map(|(_, end)| end.arrival());
        // The debug teleporters keep the old town-spoke behavior. Road links
        // are separate and may connect any two adjacent maps.
        let debug_allowed = (origin == "town") != (destination == "town")
            && self.near_service(id, 108)
            && self.portal(destination).is_some();
        if road.is_none() && !debug_allowed {
            return Ok(false);
        }
        self.transfer(id, destination, road, save)
    }

    /// Internal movement only. A missing arrival uses the same spawn as first login.
    pub(crate) fn transfer(
        &mut self,
        id: i64,
        destination: &str,
        arrival: Option<Point>,
        save: impl FnOnce(String, String, Point) -> anyhow::Result<()>,
    ) -> anyhow::Result<bool> {
        let (Some(player), Some(map)) = (self.player(id), self.maps.get(destination)) else {
            return Ok(false);
        };
        let cell = map.nearest(arrival.unwrap_or_else(|| map.spawn()), 750, 500);
        if cell < 0 {
            return Ok(false);
        }
        let point = map.point(cell);
        let from = player.region.clone();
        let movement = MovementState::new(point, PLAYER_SPEED)?;
        save(from, destination.to_string(), point)?;
        self.replace_player(
            id,
            Player {
                region: destination.to_string(),
                movement,
            },
        );
        Ok(true)
    }

    pub fn enable_npcs(
        &mut self,
        region: &str,
        directory: &Path,
        data_dir: &Path,
        content_dir: &Path,
    ) -> anyhow::Result<()> {
        self.enable_npcs_with(region, directory, data_dir, content_dir, false)
    }

    #[cfg(test)]
    pub fn enable_npcs_with_defaults(
        &mut self,
        region: &str,
        directory: &Path,
        data_dir: &Path,
        content_dir: &Path,
    ) -> anyhow::Result<()> {
        self.enable_npcs_with(region, directory, data_dir, content_dir, true)
    }

    fn enable_npcs_with(
        &mut self,
        region: &str,
        directory: &Path,
        data_dir: &Path,
        content_dir: &Path,
        use_defaults: bool,
    ) -> anyhow::Result<()> {
        let map = self
            .maps
            .get(region)
            .ok_or_else(|| anyhow::anyhow!("Unknown region: {region}"))?;
        let layout = if use_defaults {
            NpcLayout::with_defaults(map, directory, data_dir, content_dir)?
        } else {
            NpcLayout::new(map, directory, data_dir, content_dir)?
        };
        let blocked = layout.blocked().to_vec();
        self.npcs.insert(region.to_string(), layout);
        self.maps
            .get_mut(region)
            .expect("checked map")
            .set_blocked(blocked);
        Ok(())
    }

    pub fn npcs(&self, region: &str) -> Option<&NpcLayout> {
        self.npcs.get(region)
    }

    #[allow(dead_code)] // Wired when the NPC editor command is ported.
    pub(crate) fn save_npcs(&mut self, region: &str, draft: Draft) -> anyhow::Result<Editor> {
        let map = self
            .maps
            .get_mut(region)
            .ok_or_else(|| anyhow::anyhow!("Unknown region: {region}"))?;
        let layout = self
            .npcs
            .get_mut(region)
            .ok_or_else(|| anyhow::anyhow!("Unknown region: {region}"))?;
        let editor = layout.save(map, draft)?;
        map.set_blocked(layout.blocked().to_vec());
        Ok(editor)
    }

    pub fn enable_safe_zones(&mut self, region: &str, directory: &Path) -> anyhow::Result<()> {
        self.safe
            .insert(region.to_string(), SafeLayout::load(directory, region)?);
        Ok(())
    }

    pub fn safe_layout(&self, region: &str) -> Option<&SafeLayout> {
        self.safe.get(region)
    }

    pub fn safe_zones(&self, region: &str) -> &[SafeZone] {
        self.safe.get(region).map_or(&[], SafeLayout::zones)
    }

    pub(crate) fn save_safe_zones(
        &mut self,
        region: &str,
        draft: SafeDraft,
    ) -> Result<(), WorldEditError> {
        self.safe
            .get_mut(region)
            .ok_or_else(|| WorldEditError::invalid(format!("Unknown map: {region}")))?
            .save(draft)
    }

    pub fn in_safe_zone(&self, region: &str, point: Point) -> bool {
        self.safe
            .get(region)
            .is_some_and(|layout| layout.contains(point))
    }

    /// Whether a player stands in a safe zone now.
    pub fn player_safe(&self, id: i64) -> bool {
        self.player(id)
            .is_some_and(|player| self.in_safe_zone(&player.region, player.movement.position()))
    }

    pub fn teleports(&self) -> &Teleports {
        &self.teleports
    }

    /// Use the layout saved in the dashboard instead of the shipped one.
    pub fn enable_teleports(&mut self, directory: &Path) -> anyhow::Result<()> {
        self.teleports.load(directory)?;
        self.place_hubs();
        self.place_rings();
        Ok(())
    }

    pub(crate) fn save_teleports(&mut self, draft: TeleportDraft) -> Result<(), WorldEditError> {
        // Listing the ground of a map takes a while. Only changed maps need it.
        let ground: RefCell<HashMap<String, HashSet<Point>>> = RefCell::default();
        let maps = &self.maps;
        let reachable = |region: &str, point: Point| {
            maps.get(region).is_some_and(|map| {
                let cell = map.nearest(point, 750, 500);
                cell >= 0
                    && ground
                        .borrow_mut()
                        .entry(region.to_string())
                        .or_insert_with(|| map.walkable_surfaces().into_iter().collect())
                        .contains(&map.point(cell))
            })
        };
        self.teleports.save(draft, reachable)?;
        self.place_hubs();
        self.place_rings();
        Ok(())
    }

    /// Keep the ground around every teleport safe.
    fn place_rings(&mut self) {
        for (region, layout) in &mut self.safe {
            layout.set_rings(self.teleports.ring_spots(region));
        }
    }

    fn place_hubs(&mut self) {
        for (region, portal) in &mut self.gates {
            if let Some(gate) = self.teleports.hub(region) {
                *portal = Portal {
                    position: gate.site(),
                    approach: gate.arrival(),
                };
            }
        }
    }

    pub fn near_service(&self, id: i64, service: i32) -> bool {
        let Some(player) = self.player(id) else {
            return false;
        };
        let region = &player.region;
        let station = if service == 108 {
            self.portal(region)
        } else {
            match self.npcs.get(region) {
                Some(layout) => layout.service(service),
                None => self
                    .maps
                    .get(region)
                    .and_then(|map| map.services().get(&service).copied()),
            }
        };
        station.is_some_and(|station| {
            distance_squared(player.movement.position(), station) <= 2450_i64 * 2450
        })
    }

    pub fn near_npc(&self, id: i64, npc: i32) -> bool {
        let Some(player) = self.player(id) else {
            return false;
        };
        let actor = self
            .npcs
            .get(&player.region)
            .and_then(|layout| layout.actor(npc));
        actor.is_some_and(|actor| {
            distance_squared(player.movement.position(), actor) <= 2450_i64 * 2450
        })
    }

    /// The key of an NPC within reach.
    pub fn npc_in_reach(&self, id: i64, npc: i32) -> Option<&str> {
        if !self.near_npc(id, npc) {
            return None;
        }
        let layout = self.npcs.get(&self.player(id)?.region)?;
        let row = layout.rows().iter().find(|row| row.id == npc)?;
        Some(&row.key)
    }

    /// Whether the player stands at a road from one map to the other.
    pub fn at_road(&self, id: i64, origin: &str, destination: &str) -> bool {
        self.player(id).is_some_and(|player| {
            self.road_at(origin, destination, player.movement.position())
                .is_some()
        })
    }

    pub fn can_collect(&self, id: i64, region: &str, point: Point, anchor: Point) -> bool {
        let Some(player) = self.player(id) else {
            return false;
        };
        if player.region != region
            || distance_squared(player.movement.position(), point) > 3000_i64 * 3000
        {
            return false;
        }
        self.anchor(id)
            .is_some_and(|from| self.clear(region, from, anchor))
    }

    pub fn clear(&self, region: &str, start: Point, anchor: Point) -> bool {
        self.maps
            .get(region)
            .is_some_and(|map| clear_segment(map, start, anchor))
    }

    pub fn anchor(&self, id: i64) -> Option<Point> {
        let player = self.player(id)?;
        player
            .movement
            .navigation_anchor(self.maps.get(&player.region)?)
    }

    pub(crate) fn approach_resource(&mut self, id: i64, target: Point, tick: i64) -> bool {
        let Some(player) = self.players.get_mut(&id) else {
            return false;
        };
        let region = player.region.clone();
        let Some(map) = self.maps.get(&region) else {
            return false;
        };
        let Some(planner) = self.planners.get_mut(&region) else {
            return false;
        };
        planner.approach_resource(map, &mut player.movement, target.horizontal(), tick)
    }

    /// A route for a monster that stores its own movement state.
    pub fn monster_route(
        &mut self,
        region: &str,
        from: Point,
        destination: Point,
    ) -> Option<Vec<Point>> {
        self.monster_route_for(region, None, from, destination)
    }

    /// Species-aware route. Java forbids the desert rampart for every species
    /// and the raised bridge rectangle for `road_*` monsters in ruins2.
    pub fn monster_route_for(
        &mut self,
        region: &str,
        species: Option<&str>,
        from: Point,
        destination: Point,
    ) -> Option<Vec<Point>> {
        let map = self.maps.get(region)?;
        let planner = self.planners.get_mut(region)?;
        let safe = self.safe.get(region);
        let path = planner.route_near(map, from, destination, 750, 500)?;
        let forbidden = |point: &Point| monster_forbidden_point(safe, region, species, *point);
        if !path.iter().any(forbidden) {
            return Some(path);
        }
        if safe.is_none_or(|safe| safe.zones().is_empty()) {
            return None;
        }
        // A monster that ended up inside a zone may walk straight out of it.
        if safe.is_some_and(|safe| safe.contains(from)) {
            let inside = |point: &&Point| safe.is_some_and(|safe| safe.contains(**point));
            return (!path.iter().skip_while(inside).any(forbidden)
                && path.last().is_some_and(|end| !forbidden(end)))
            .then_some(path);
        }
        // Walk around a zone that lies on the direct route.
        let goal = *path.last()?;
        if forbidden(&goal) {
            return None;
        }
        planner.filtered_route(map, from, goal, 2500, Some(&forbidden), None)
    }

    /// A route that stays within `limit` metres of home. The short search
    /// covers open ground. Behind a large building or rock it runs out of
    /// steps, or its route leaves the area, so search the whole area then.
    pub fn monster_route_within(
        &mut self,
        region: &str,
        species: Option<&str>,
        from: Point,
        destination: Point,
        home: Option<Point>,
        limit: f64,
    ) -> Option<Vec<Point>> {
        // A monster knocked past its limit may still walk back.
        let limit = home.map_or(i64::MAX, |home| {
            ((limit * limit * 1_000_000.0) as i64).max(distance_squared(home, from))
        });
        let outside =
            |point: &Point| home.is_some_and(|home| distance_squared(home, *point) > limit);
        if let Some(path) = self.monster_route_for(region, species, from, destination)
            && !path.iter().any(outside)
        {
            return Some(path);
        }
        let map = self.maps.get(region)?;
        let planner = self.planners.get_mut(region)?;
        let safe = self.safe.get(region);
        let blocked = |point: &Point| {
            outside(point) || monster_forbidden_point(safe, region, species, *point)
        };
        let goal = map.nearest(destination, 750, 500);
        if goal < 0 || blocked(&map.point(goal)) {
            return None;
        }
        planner.filtered_route(
            map,
            from,
            map.point(goal),
            PURSUIT_BUDGET,
            Some(&blocked),
            None,
        )
    }

    /// A filtered route used when another monster blocks the next step.
    /// Java's `MonsterPopulation.detour` searches 1200 nodes with the same
    /// sanctuary, home limit, body, and target-reach predicates.
    pub fn monster_detour_route(
        &mut self,
        region: &str,
        from: Point,
        goal: Point,
        home: Option<Point>,
        limit: f64,
        reach: Option<f64>,
        blocked: &dyn Fn(&Point) -> bool,
    ) -> Option<Vec<Point>> {
        self.monster_detour_route_for(region, None, from, goal, home, limit, reach, blocked)
    }

    /// Species-aware detour route with the same forbidden footprint.
    pub fn monster_detour_route_for(
        &mut self,
        region: &str,
        species: Option<&str>,
        from: Point,
        goal: Point,
        home: Option<Point>,
        limit: f64,
        reach: Option<f64>,
        blocked: &dyn Fn(&Point) -> bool,
    ) -> Option<Vec<Point>> {
        {
            let map = self.maps.get(region)?;
            let planner = self.planners.get_mut(region)?;
            let safe = self.safe.get(region);
            let blocked_all = |point: &Point| {
                monster_forbidden_point(safe, region, species, *point)
                    || home.is_some_and(|home| {
                        distance_squared(home, *point) as f64 > limit * limit * 1_000_000.0
                    })
                    || blocked(point)
            };
            let in_range = |point: &Point| {
                reach.is_some_and(|reach| {
                    distance_squared(*point, goal) as f64 <= reach * reach * 1_000_000.0
                        && clear_segment(map, *point, goal)
                })
            };
            let goal_filter: Option<&dyn Fn(&Point) -> bool> =
                reach.map(|_| &in_range as &dyn Fn(&Point) -> bool);
            planner.filtered_route(map, from, goal, 1200, Some(&blocked_all), goal_filter)
        }
    }

    /// True where monsters may not walk or select a target. The rampart
    /// footprint includes its gate approaches.
    pub fn monster_sanctuary(&self, region: &str, point: Point) -> bool {
        inside_monster_sanctuary(region, point)
    }

    /// Java's `MonsterPopulation.forbidden`: rampart for all species and the
    /// ruins2 raised-bridge rectangle for `road_*` monsters. Safe zones are
    /// closed to every monster.
    pub fn monster_forbidden(&self, region: &str, species: Option<&str>, point: Point) -> bool {
        monster_forbidden_point(self.safe.get(region), region, species, point)
    }

    pub(crate) fn chase(&mut self, id: i64, target: Point, tick: i64) -> bool {
        let Some(player) = self.players.get_mut(&id) else {
            return false;
        };
        let region = player.region.clone();
        let Some(map) = self.maps.get(&region) else {
            return false;
        };
        let Some(planner) = self.planners.get_mut(&region) else {
            return false;
        };
        planner.request_movement(
            map,
            &mut player.movement,
            MovementOwner::CombatChase,
            target.horizontal(),
            tick,
        )
    }

    pub(crate) fn push(&mut self, id: i64, source: Point, tick: i64, tiles: i32) -> bool {
        let Some(player) = self.players.get_mut(&id) else {
            return false;
        };
        let Some(map) = self.maps.get(&player.region) else {
            return false;
        };
        player.movement.push(map, source, tick, tiles, None)
    }

    pub(crate) fn start_forced_path(&mut self, id: i64, path: &[Point], tick: i64) -> bool {
        if path.is_empty() {
            return false;
        }
        let Some(player) = self.players.get_mut(&id) else {
            return false;
        };
        player
            .movement
            .start_moving_fresh(MovementOwner::Forced, path, tick);
        true
    }

    pub(crate) fn stop_any(&mut self, id: i64, tick: i64) -> bool {
        let Some(player) = self.players.get_mut(&id) else {
            return false;
        };
        player.movement.stop_moving(tick);
        true
    }

    pub(crate) fn teleport_point(&mut self, id: i64, destination: Point, tick: i64) -> bool {
        let Some(player) = self.players.get_mut(&id) else {
            return false;
        };
        let Some(map) = self.maps.get(&player.region) else {
            return false;
        };
        if map.surface(destination, 0) < 0 {
            return false;
        }
        player.movement.teleport_to(destination, tick);
        true
    }

    /// A forced route that uses Java's smaller search budget and excludes
    /// the starting navigation cell.
    pub(crate) fn forced_route(
        &mut self,
        region: &str,
        from: Point,
        destination: Point,
        budget: i32,
    ) -> Option<Vec<Point>> {
        let map = self.maps.get(region)?;
        let planner = self.planners.get_mut(region)?;
        let mut path = planner.filtered_route_cost(map, from, destination, budget, None, None)?;
        if path.len() <= 1 {
            return None;
        }
        path.remove(0);
        Some(path)
    }

    pub(crate) fn relocate(&mut self, id: i64, destination: Point) {
        let Some(anchor) = self.anchor(id) else {
            return;
        };
        let Some(region) = self.player(id).map(|player| player.region.clone()) else {
            return;
        };
        let Some(map) = self.maps.get(&region) else {
            return;
        };
        if map.surface(destination, 0) >= 0
            && clear_segment(map, anchor, destination)
            && let Ok(movement) = MovementState::new(destination, PLAYER_SPEED)
        {
            self.replace_player(id, Player { region, movement });
        }
    }

    /// Put a player on a walkable point without checking the way there.
    #[cfg(test)]
    pub(crate) fn place_for_test(&mut self, id: i64, destination: Point) {
        if let Some(region) = self.player(id).map(|player| player.region.clone())
            && let Ok(movement) = MovementState::new(destination, PLAYER_SPEED)
        {
            self.replace_player(id, Player { region, movement });
        }
    }

    pub(crate) fn revive(&mut self, id: i64) {
        let Some(region) = self.player(id).map(|player| player.region.clone()) else {
            return;
        };
        self.remove_player(id);
        self.spawn(id, &region);
    }

    pub(crate) fn speed(&mut self, id: i64, percent: i32) {
        if let Some(player) = self.players.get_mut(&id) {
            player.movement.set_speed_percent(percent);
        }
    }

    pub(crate) fn move_to(
        &mut self,
        id: i64,
        destination: WorldPosition,
        tick: i64,
    ) -> WorldResult {
        let Some(player) = self.players.get_mut(&id) else {
            return WorldResult::UnknownPlayer;
        };
        let region = player.region.clone();
        let Some(map) = self.maps.get(&region) else {
            return WorldResult::Rejected;
        };
        let Some(planner) = self.planners.get_mut(&region) else {
            return WorldResult::Rejected;
        };
        if planner.request_movement(
            map,
            &mut player.movement,
            MovementOwner::Manual,
            destination,
            tick,
        ) {
            WorldResult::Accepted
        } else {
            WorldResult::Rejected
        }
    }

    pub fn remaining_route(&self, id: i64) -> Vec<Point> {
        self.player(id)
            .map(|player| player.movement.snapshot_world_waypoints())
            .unwrap_or_default()
    }

    pub(crate) fn stop(&mut self, id: i64, tick: i64) -> WorldResult {
        let Some(player) = self.players.get_mut(&id) else {
            return WorldResult::UnknownPlayer;
        };
        if !MovementOwner::can_override(MovementOwner::Manual, player.movement.owner()) {
            return WorldResult::Rejected;
        }
        player.movement.stop_moving(tick);
        WorldResult::Stopped
    }

    pub(crate) fn despawn(&mut self, id: i64) {
        self.remove_player(id);
    }

    pub fn position(&self, id: i64) -> Option<Point> {
        self.player(id).map(|player| player.movement.position())
    }

    pub fn snapshot(&self, id: i64) -> Option<Snapshot> {
        self.player(id).map(|player| player.snapshot(id))
    }

    /// The players on one map, in the order they joined.
    pub fn players_in(&self, region: &str) -> impl Iterator<Item = i64> {
        self.players
            .iter()
            .filter(move |(_, player)| player.region == region)
            .map(|(id, _)| *id)
    }

    pub fn moving_players(&self) -> Vec<i64> {
        self.players
            .iter()
            .filter(|(_, player)| player.movement.is_moving())
            .map(|(id, _)| *id)
            .collect()
    }

    pub(crate) fn advance(&mut self, id: i64, tick: i64) -> Option<MovementAdvanceResult> {
        let player = self.players.get_mut(&id)?;
        if !player.movement.is_moving() || !player.movement.begin_advance(tick) {
            return None;
        }
        Some(advance_movement(&mut player.movement, tick))
    }

    fn player(&self, id: i64) -> Option<&Player> {
        self.players.get(&id)
    }

    fn replace_player(&mut self, id: i64, player: Player) {
        self.players.insert(id, player);
    }

    fn remove_player(&mut self, id: i64) {
        self.players.shift_remove(&id);
    }
}

/// Cells one thorough monster route search may visit. A leash of 22 m covers
/// about 24,000 cells of open ground.
const PURSUIT_BUDGET: i32 = 30_000;

fn inside_monster_sanctuary(region: &str, point: Point) -> bool {
    region == "desert" && point.x.abs() <= 52_250 && (-52_250..=55_250).contains(&point.y)
}

fn monster_forbidden_point(
    safe: Option<&SafeLayout>,
    region: &str,
    species: Option<&str>,
    point: Point,
) -> bool {
    inside_monster_sanctuary(region, point)
        || safe.is_some_and(|safe| safe.contains(point))
        || (region == "ruins2"
            && species.is_some_and(|species| species.starts_with("road_"))
            && (-73_000..=81_000).contains(&point.x)
            && (-84_000..=34_000).contains(&point.y))
}

fn distance_squared(a: Point, b: Point) -> i64 {
    let rise = a.height as i64 - b.height as i64;
    a.horizontal().distance_squared(b.horizontal()) + rise * rise
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
    use crate::content::regions;

    fn world() -> World {
        let maps_dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("maps");
        World::load_regions(&maps_dir, &regions::ALL).unwrap()
    }

    #[test]
    fn manual_walk_keeps_a_local_anchor_and_restores_mid_segment() {
        let mut world = world();
        assert_eq!(world.spawn(1, "town"), WorldResult::Spawned);
        let goal = WorldPosition::new(3250, 6250);
        assert_eq!(world.move_to(1, goal, 0), WorldResult::Accepted);
        assert_eq!(world.remaining_route(1).len(), 1);
        for tick in 1..40 {
            world.advance(1, tick).unwrap();
            let position = world.position(1).unwrap();
            let anchor = world.anchor(1).unwrap();
            assert!(
                anchor
                    .horizontal()
                    .chebyshev_distance(position.horizontal())
                    <= 250
            );
        }
        let here = world.position(1).unwrap();
        let other = WorldPosition::new(-1250, 5250);
        assert_eq!(world.move_to(1, other, 40), WorldResult::Accepted);
        assert_eq!(world.remaining_route(1).len(), 1);
        assert_eq!(world.location(1).unwrap().start, here);
        for tick in 41..61 {
            world.advance(1, tick).unwrap();
        }
        world.stop(1, 61);
        assert_eq!(
            world.restore(2, "town", world.location(1)),
            WorldResult::Spawned
        );
        assert_eq!(world.position(1), world.position(2));
        assert_eq!(world.anchor(1), world.anchor(2));
        assert!(world.remaining_route(2).is_empty());
        assert!(world.chase(2, here, 62));
        let first = world.remaining_route(2)[0];
        assert!(
            first
                .horizontal()
                .chebyshev_distance(world.position(2).unwrap().horizontal())
                <= 250
        );
    }

    #[test]
    fn spawn_move_stop_and_duplicate_spawn_match_java() {
        let mut world = world();
        assert_eq!(world.spawn(1, "wetlands"), WorldResult::Spawned);
        assert_eq!(world.spawn(2, "town"), WorldResult::Spawned);
        assert_eq!(world.spawn(1, "town"), WorldResult::InvalidSpawn);
        let target = WorldPosition::new(-11250, -4750);
        assert_eq!(world.move_to(1, target, 0), WorldResult::Accepted);
        assert_eq!(
            world.move_to(2, WorldPosition::new(5850, 12850), 0),
            WorldResult::Rejected
        );
        assert_eq!(world.move_to(3, target, 0), WorldResult::UnknownPlayer);
        let before = world.snapshot(1).unwrap();
        world.advance(1, 1);
        let after = world.snapshot(1).unwrap();
        assert!(
            after
                .position
                .horizontal()
                .distance_squared(before.position.horizontal())
                <= 42 * 42
        );
        assert_eq!(world.stop(1, 2), WorldResult::Stopped);
        assert_eq!(world.snapshot(1).unwrap().owner, MovementOwner::None);
        assert_eq!(world.stop(99, 2), WorldResult::UnknownPlayer);
    }

    #[test]
    fn teleport_requires_the_gate_and_changes_region() {
        let mut world = world();
        assert_eq!(world.spawn(1, "town"), WorldResult::Spawned);
        let target = world.snapshot(1).unwrap().position;
        // A fresh player is not near the gate.
        assert!(
            !world
                .teleport(1, "town", "wetlands", |_, _, _| Ok(()))
                .unwrap()
        );
        let approach = world.approach("town").unwrap();
        // Place the player on the gate's reachable approach cell.
        world.relocate(1, approach);
        assert!(
            world
                .teleport(1, "town", "wetlands", |_, _, _| Ok(()))
                .unwrap()
        );
        assert_eq!(world.snapshot(1).unwrap().region, "wetlands");
        assert_ne!(world.snapshot(1).unwrap().position, target);
    }

    #[test]
    fn lantern_deep_roads_work_in_both_directions() {
        let mut world = world();
        for (origin, destination) in [
            ("graveyard", "cave2"),
            ("cave2", "graveyard"),
            ("wetlands", "cave2"),
            ("cave2", "wetlands"),
        ] {
            let (site, arrival) = world
                .teleports
                .routes()
                .find(|(from, to)| from.region == origin && to.region == destination)
                .map(|(from, to)| (from.site(), to.arrival()))
                .unwrap();
            let map = world.map(origin).unwrap();
            let point = map.point(map.nearest(site, 750, 500));
            world.replace_player(
                1,
                Player {
                    region: origin.to_string(),
                    movement: MovementState::new(point, PLAYER_SPEED).unwrap(),
                },
            );
            assert!(
                world
                    .teleport(1, origin, destination, |_, _, _| Ok(()))
                    .unwrap()
            );
            let landed = world.snapshot(1).unwrap();
            assert_eq!(landed.region, destination);
            assert!(distance_squared(landed.position, arrival) <= 750 * 750);
        }
    }

    #[test]
    fn road_portals_validate_pairwise_origins_and_land_at_the_paired_approach() {
        let mut world = world();
        assert_eq!(world.spawn(1, "pines"), WorldResult::Spawned);
        // The pines north portal is the road link to Flying Islands.
        let (north, arrival) = world
            .teleports
            .routes()
            .find(|(from, _)| from.id == "pines_N")
            .map(|(from, to)| (from.site(), to.arrival()))
            .expect("island-pines link");
        let point = {
            let map = world.map("pines").unwrap();
            let cell = map.nearest(north, 750, 500);
            assert!(
                cell >= 0,
                "pines north road portal is not on the server nav"
            );
            map.point(cell)
        };
        world.replace_player(
            1,
            Player {
                region: "pines".to_string(),
                movement: MovementState::new(point, PLAYER_SPEED).unwrap(),
            },
        );
        assert!(
            world
                .teleport(1, "pines", "island", |_, _, _| Ok(()))
                .unwrap()
        );
        let landed = world.snapshot(1).unwrap();
        assert_eq!(landed.region, "island");
        assert!(
            landed
                .position
                .horizontal()
                .distance_squared(arrival.horizontal())
                <= 1000 * 1000
        );
    }

    #[test]
    fn road_portal_rejects_a_player_only_near_a_different_teleporter() {
        let mut world = world();
        assert_eq!(world.spawn(1, "pines"), WorldResult::Spawned);
        // The debug gate is not the pines north road portal.
        let debug_approach = world.approach("pines").unwrap();
        world.relocate(1, debug_approach);
        assert!(
            !world
                .teleport(1, "pines", "island", |_, _, _| Ok(()))
                .unwrap()
        );
    }

    #[test]
    fn saved_teleports_move_and_lead_elsewhere() {
        use crate::game::models::teleport::TeleportDraft;
        let directory = tempfile::tempdir().unwrap();
        let mut world = world();
        world.enable_teleports(directory.path()).unwrap();
        let mut draft: TeleportDraft = serde_json::from_value(world.teleports().editor()).unwrap();
        // Pines north used to lead to the islands and town north to the pines.
        let spot = world.approach("pines").unwrap();
        for gate in &mut draft.gates {
            if gate.id == "pines_N" {
                gate.position = [spot.x, spot.height, spot.y].map(|v| f64::from(v) / 1000.0);
                gate.position[0] += 10.0;
                gate.approach = gate.position;
            }
        }
        draft
            .links
            .retain(|link| !link.iter().any(|id| id == "pines_N" || id == "town_N"));
        draft.links.push(["pines_N".into(), "town_N".into()]);
        let site = crate::game::models::teleport::point(
            draft
                .gates
                .iter()
                .find(|gate| gate.id == "pines_N")
                .unwrap()
                .position,
        );
        world.save_teleports(draft).unwrap();
        world.spawn(1, "pines");
        world.relocate(1, site);
        let mut go = |to| world.teleport(1, "pines", to, |_, _, _| Ok(())).unwrap();
        assert!(!go("island"), "the old route is gone");
        assert!(go("town"));
        let town = world.map("town").unwrap();
        let arrival = Point::new(15_000, -81_000, -292);
        let landed = world.snapshot(1).unwrap().position;
        assert_eq!(landed, town.point(town.nearest(arrival, 750, 500)));
    }

    #[test]
    fn every_teleport_has_a_safe_ring_that_moves_along() {
        use crate::game::models::teleport::{TeleportDraft, point};
        let directory = tempfile::tempdir().unwrap();
        let mut world = world();
        for region in regions::ALL {
            world.enable_safe_zones(region, directory.path()).unwrap();
        }
        world.enable_teleports(directory.path()).unwrap();
        let mut draft: TeleportDraft = serde_json::from_value(world.teleports().editor()).unwrap();
        for gate in &draft.gates {
            assert!(world.in_safe_zone(&gate.region, gate.site()), "{}", gate.id);
            assert!(world.in_safe_zone(&gate.region, gate.arrival()));
        }
        let gate = draft.gates.iter_mut().find(|g| g.id == "pines_N").unwrap();
        let old = gate.site();
        // Away from the arrival spot the ring ends after 5 m.
        let away = (gate.position[2] - gate.approach[2]).signum();
        let beside = |metres: f64| {
            let mut spot = gate.position;
            spot[2] += away * metres;
            point(spot)
        };
        assert!(world.in_safe_zone("pines", beside(5.0)));
        assert!(!world.in_safe_zone("pines", beside(5.001)));

        let spot = world.approach("pines").unwrap();
        gate.position = [spot.x + 10_000, spot.height, spot.y].map(|v| f64::from(v) / 1000.0);
        gate.approach = gate.position;
        let new = gate.site();
        world.save_teleports(draft).unwrap();
        assert!(world.in_safe_zone("pines", new));
        assert!(!world.in_safe_zone("pines", old));
        // Saving the drawn zones cannot remove a ring.
        let mut zones = world.safe_layout("pines").unwrap().editor();
        zones["areas"] = serde_json::json!([]);
        let zones = serde_json::from_value(zones).unwrap();
        world.save_safe_zones("pines", zones).unwrap();
        assert!(world.in_safe_zone("pines", new));
    }

    #[test]
    fn debug_teleporters_still_allow_town_spoke_travel() {
        let mut world = world();
        assert_eq!(world.spawn(1, "town"), WorldResult::Spawned);
        let debug_approach = world.approach("town").unwrap();
        world.relocate(1, debug_approach);
        assert!(
            world
                .teleport(1, "town", "wetlands", |_, _, _| Ok(()))
                .unwrap()
        );
        assert_eq!(world.snapshot(1).unwrap().region, "wetlands");
    }

    #[test]
    fn dragon_lair_arrival_is_protected_and_the_east_gate_returns_to_town() {
        let directory = tempfile::tempdir().unwrap();
        let mut world = world();
        let lair = "dragon_lair";
        world.enable_safe_zones(lair, directory.path()).unwrap();
        world.enable_teleports(directory.path()).unwrap();
        assert_eq!(world.spawn(1, "town"), WorldResult::Spawned);
        world.relocate(1, world.approach("town").unwrap());
        assert!(world.teleport(1, "town", lair, |_, _, _| Ok(())).unwrap());
        let spawn = world.snapshot(1).unwrap().position;
        let gate = world.portal(lair).unwrap();
        assert!(gate.x > spawn.x && (gate.y - spawn.y).abs() <= 500);
        assert!(world.player_safe(1));
        let arena = WorldPosition::new(0, 26_000);
        let back = world.approach(lair).unwrap().horizontal();
        for (start, destination) in [(0, arena), (1_000, back)] {
            assert_eq!(world.move_to(1, destination, start), WorldResult::Accepted);
            for tick in start + 1..=start + 1_000 {
                if world.advance(1, tick).is_none() {
                    break;
                }
            }
            let at = world.snapshot(1).unwrap().position.horizontal();
            assert!(at.distance_squared(destination) <= 500 * 500);
        }
        assert!(world.teleport(1, lair, "town", |_, _, _| Ok(())).unwrap());
        assert_eq!(world.snapshot(1).unwrap().region, "town");
    }

    #[test]
    fn the_teleporter_leads_into_the_lantern_deep_and_back() {
        let directory = tempfile::tempdir().unwrap();
        let mut world = world();
        world.enable_safe_zones("cave2", directory.path()).unwrap();
        world.enable_teleports(directory.path()).unwrap();
        assert_eq!(world.spawn(1, "town"), WorldResult::Spawned);
        world.relocate(1, world.approach("town").unwrap());
        assert!(
            world
                .teleport(1, "town", "cave2", |_, _, _| Ok(()))
                .unwrap()
        );
        assert_eq!(world.snapshot(1).unwrap().region, "cave2");
        assert!(world.player_safe(1));
        world.relocate(1, world.approach("cave2").unwrap());
        assert!(
            world
                .teleport(1, "cave2", "town", |_, _, _| Ok(()))
                .unwrap()
        );
        assert_eq!(world.snapshot(1).unwrap().region, "town");
    }

    #[test]
    fn monsters_do_not_route_into_the_desert_rampart() {
        let mut world = world();
        assert!(world.monster_sanctuary("desert", Point::new(0, 0, 0)));
        assert!(!world.monster_sanctuary("desert", Point::new(60_000, 0, 0)));
        let surfaces = world.map("desert").unwrap().walkable_surfaces();
        let inside = surfaces
            .iter()
            .copied()
            .find(|point| world.monster_sanctuary("desert", *point))
            .unwrap();
        let outside = surfaces
            .iter()
            .copied()
            .find(|point| !world.monster_sanctuary("desert", *point))
            .unwrap();
        assert!(world.monster_route("desert", outside, inside).is_none());
    }

    #[test]
    fn road_monsters_avoid_the_ruins2_raised_bridge() {
        let mut world = world();
        let road = Some("road_warden");
        assert!(world.monster_forbidden("ruins2", road, Point::new(0, 0, 0)));
        assert!(!world.monster_forbidden("ruins2", Some("golem1"), Point::new(0, 0, 0)));
        let surfaces = world.map("ruins2").unwrap().walkable_surfaces();
        let inside = surfaces
            .iter()
            .copied()
            .find(|point| world.monster_forbidden("ruins2", road, *point))
            .unwrap();
        let outside = surfaces
            .iter()
            .copied()
            .find(|point| !world.monster_forbidden("ruins2", road, *point))
            .unwrap();
        assert!(
            world
                .monster_route_for("ruins2", road, outside, inside)
                .is_none()
        );
    }

    #[test]
    fn npc_proximity_uses_layout_points() {
        let maps_dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("maps");
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let mut world = world();
        let edits = tempfile::tempdir().unwrap();
        for region in regions::ALL {
            world
                .enable_npcs(
                    region,
                    edits.path(),
                    &root.join("data"),
                    &root.join("backend_v2/data"),
                )
                .unwrap();
        }
        assert_eq!(world.spawn(1, "town"), WorldResult::Spawned);
        let approach = world.approach("town").unwrap();
        world.relocate(1, approach);
        assert!(world.near_service(1, 108));
        let _ = maps_dir;
    }
}
