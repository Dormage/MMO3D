//! Movement state, owner priority, planning, and per-tick advancement.
//!
//! A stopped player can still be partway along an edge. Positions are in
//! thousandths of a gameplay unit, matching the Java `MovementState`.

use std::collections::VecDeque;

use crate::game::models::nav::{NavigationMap, Point};
use crate::game::models::position::{Position, WorldPosition, java_round};

/// Java `GameTiming.SERVER_TPS`.
pub const SERVER_TPS: i32 = 100;

/// Forced charge movement uses ten times the base speed.
pub const FORCED_SPEED_MULTIPLIER: i32 = 10;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MovementOwner {
    None,
    MonsterAi,
    PendingInteraction,
    CombatChase,
    Manual,
    Forced,
}

impl MovementOwner {
    pub fn priority(self) -> i32 {
        match self {
            Self::Forced => 5,
            Self::Manual => 4,
            Self::CombatChase => 3,
            Self::PendingInteraction => 2,
            Self::MonsterAi => 1,
            Self::None => 0,
        }
    }

    pub fn can_override(incoming: Self, current: Self) -> bool {
        incoming.priority() >= current.priority()
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::None => "NONE",
            Self::MonsterAi => "MONSTER_AI",
            Self::PendingInteraction => "PENDING_INTERACTION",
            Self::CombatChase => "COMBAT_CHASE",
            Self::Manual => "MANUAL",
            Self::Forced => "FORCED",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Location {
    pub start: Point,
    pub end: Point,
    pub progress: i32,
}

impl From<Point> for crate::storage::store::Point {
    fn from(point: Point) -> Self {
        Self {
            x: point.x,
            y: point.y,
            height: point.height,
        }
    }
}

impl From<Location> for crate::storage::store::Location {
    fn from(location: Location) -> Self {
        Self {
            start: location.start.into(),
            end: location.end.into(),
            progress: location.progress,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct MovementAdvanceResult {
    pub world_position: WorldPosition,
    pub tile_position: Position,
    pub tile_changed: bool,
    pub arrived: bool,
}

#[derive(Debug, Clone)]
pub struct MovementState {
    waypoints: VecDeque<Point>,
    speed_percent: i32,
    speed_milli_tiles_per_second: i32,
    owner: MovementOwner,
    movement_sequence: u64,
    last_movement_update_tick: i64,
    last_advance_tick: i64,
    position: Point,
    from: Point,
    toward: Option<Point>,
    progress: i32,
    last_direction: (i32, i32),
}

impl MovementState {
    pub fn new(initial: Point, tiles_per_second: i32) -> anyhow::Result<Self> {
        if tiles_per_second <= 0 {
            anyhow::bail!("Invalid speed");
        }
        let speed = tiles_per_second
            .checked_mul(crate::game::models::position::TILE_SCALE)
            .ok_or_else(|| anyhow::anyhow!("Invalid speed"))?;
        Ok(Self {
            waypoints: VecDeque::new(),
            speed_percent: 100,
            speed_milli_tiles_per_second: speed,
            owner: MovementOwner::None,
            movement_sequence: 0,
            last_movement_update_tick: -1,
            last_advance_tick: -1,
            position: initial,
            from: initial,
            toward: None,
            progress: 0,
            last_direction: (0, 0),
        })
    }

    pub fn location(&self) -> Location {
        Location {
            start: self.from,
            end: self.toward.unwrap_or(self.from),
            progress: self.progress,
        }
    }

    pub fn restore_edge(&mut self, end: Point, distance: i32) {
        if distance <= 0 {
            return;
        }
        self.toward = Some(end);
        if distance >= self.edge_length() {
            self.toward = None;
            return;
        }
        self.waypoints.push_back(end);
        self.advance_edge(distance, 0);
        self.waypoints.clear();
    }

    pub fn position(&self) -> Point {
        self.position
    }

    pub fn world_position(&self) -> WorldPosition {
        self.position.horizontal()
    }

    pub fn tile_position(&self) -> Position {
        self.world_position().tile_position()
    }

    pub fn last_direction(&self) -> (i32, i32) {
        self.last_direction
    }

    pub fn is_moving(&self) -> bool {
        !self.waypoints.is_empty()
    }

    pub fn movement_sequence(&self) -> u64 {
        self.movement_sequence
    }

    pub fn last_movement_update_tick(&self) -> i64 {
        self.last_movement_update_tick
    }

    pub fn owner(&self) -> MovementOwner {
        self.owner
    }

    pub fn speed_milli_tiles_per_second(&self) -> i32 {
        let base = self.speed_milli_tiles_per_second;
        if self.owner == MovementOwner::Forced {
            base * FORCED_SPEED_MULTIPLIER
        } else {
            base * self.speed_percent / 100
        }
    }

    pub fn snapshot_world_waypoints(&self) -> Vec<Point> {
        self.waypoints.iter().copied().collect()
    }

    pub fn next_step(&self) -> Option<Point> {
        self.waypoints.front().copied()
    }

    pub fn goal(&self) -> Option<Point> {
        self.waypoints.back().copied()
    }

    pub fn anchor(&self) -> Point {
        match self.toward {
            Some(toward) if self.progress * 2 >= self.edge_length() => toward,
            _ => self.from,
        }
    }

    /// The nearer endpoint is a local navigation anchor only on a grid edge.
    /// Arbitrary segments can span an entire town or begin between centers.
    pub(crate) fn on_grid_edge(&self, map: &NavigationMap) -> bool {
        let step = map.cell_millimetres();
        let centered =
            |p: Point| p.x.rem_euclid(step) == step / 2 && p.y.rem_euclid(step) == step / 2;
        centered(self.from)
            && self.toward.is_none_or(|end| {
                centered(end) && self.from.horizontal().chebyshev_distance(end.horizontal()) <= step
            })
    }

    pub(crate) fn navigation_anchor(&self, map: &NavigationMap) -> Option<Point> {
        if self.on_grid_edge(map) {
            return Some(self.anchor());
        }
        let id = map.surface(self.position, map.cell_millimetres() / 2);
        (id >= 0).then(|| map.point(id))
    }

    /// Only the planner supplies paths, including the verified start node.
    pub fn start_moving_along(&mut self, incoming: MovementOwner, path: &[Point], tick: i64) {
        self.waypoints.clear();
        self.waypoints.extend(path.iter().copied());
        if self.toward.is_none() {
            self.waypoints.pop_front();
        } else {
            // Complete or reverse the current edge before taking any new turn.
            // If A* immediately crosses this same edge, skip the redundant detour.
            if let Some(first) = self.waypoints.front().copied() {
                let other = if first == self.from {
                    self.toward.expect("current edge")
                } else {
                    self.from
                };
                if path.len() > 1 && path[1] == other {
                    self.waypoints.pop_front();
                }
            }
            if self.waypoints.front().copied() == Some(self.from) {
                self.progress = self.edge_length() - self.progress;
                let swap = self.from;
                self.from = self.toward.expect("current edge");
                self.toward = Some(swap);
            }
        }
        self.owner = incoming;
        self.movement_sequence += 1;
        self.last_movement_update_tick = tick;
        self.remember_path_direction();
    }

    /// Replace the route from the current interpolated position. The supplied
    /// waypoints exclude the starting position.
    pub fn start_moving_fresh(&mut self, incoming: MovementOwner, path: &[Point], tick: i64) {
        self.waypoints.clear();
        self.waypoints.extend(path.iter().copied());
        self.from = self.position;
        self.toward = None;
        self.progress = 0;
        self.owner = incoming;
        self.movement_sequence += 1;
        self.last_movement_update_tick = tick;
        self.remember_path_direction();
    }

    /// Teleport while preserving speed and last movement direction.
    pub fn teleport_to(&mut self, destination: Point, tick: i64) {
        if self.is_moving() {
            self.movement_sequence += 1;
        }
        self.waypoints.clear();
        self.position = destination;
        self.from = destination;
        self.toward = None;
        self.progress = 0;
        self.owner = MovementOwner::None;
        self.last_movement_update_tick = tick;
    }

    /// Trace the push cell by cell and stop at the first blocked cell.
    pub fn push(
        &mut self,
        map: &NavigationMap,
        source: Point,
        tick: i64,
        tiles: i32,
        blocked: Option<&dyn Fn(&Point) -> bool>,
    ) -> bool {
        let direction = crate::game::services::travel::tile_direction(source, self.position);
        let path = crate::game::services::travel::step_points(
            map,
            self.position,
            direction,
            tiles.max(0),
            |point| blocked.is_some_and(|predicate| predicate(point)),
        );
        if path.is_empty() {
            return false;
        }
        self.start_moving_fresh(MovementOwner::Forced, &path, tick);
        true
    }

    pub fn stop_moving(&mut self, tick: i64) {
        if self.is_moving() {
            self.movement_sequence += 1;
        }
        self.waypoints.clear();
        self.owner = MovementOwner::None;
        self.last_movement_update_tick = tick;
    }

    pub fn set_speed_percent(&mut self, percent: i32) {
        self.speed_percent = percent.clamp(20, 250);
    }

    fn remember_path_direction(&mut self) {
        let from = self.tile_position();
        for point in &self.waypoints {
            let to = point.horizontal().tile_position();
            if to != from {
                self.remember_direction(from, to);
                break;
            }
        }
    }

    fn remember_direction(&mut self, from: Position, to: Position) {
        let dx = (to.x - from.x).signum();
        let dy = (to.y - from.y).signum();
        if dx != 0 || dy != 0 {
            self.last_direction = (dx, dy);
        }
    }

    fn edge_length(&self) -> i32 {
        let Some(toward) = self.toward else {
            return 0;
        };
        let squared = self.from.horizontal().distance_squared(toward.horizontal());
        (squared as f64).sqrt().ceil() as i32
    }

    fn interpolate(&self, a: i32, b: i32, length: i32) -> i32 {
        a + java_round((b - a) as f64 * self.progress as f64 / length as f64) as i32
    }

    pub fn begin_advance(&mut self, tick: i64) -> bool {
        if tick <= self.last_advance_tick {
            return false;
        }
        self.last_advance_tick = tick;
        true
    }

    /// Record that movement was last accounted for at `tick`. A later advance
    /// starts from this tick instead of spending held ticks as catch-up movement.
    pub fn mark_held(&mut self, tick: i64) {
        self.last_movement_update_tick = tick;
    }

    pub fn advance_edge(&mut self, budget: i32, tick: i64) -> i32 {
        let Some(toward) = self.waypoints.front().copied() else {
            return budget;
        };
        self.toward = Some(toward);
        let length = self.edge_length();
        let used = budget.min(length - self.progress);
        self.progress += used;
        if self.progress == length {
            self.position = self.waypoints.pop_front().expect("current waypoint");
            self.from = self.position;
            self.toward = None;
            self.progress = 0;
            if !self.is_moving() {
                self.owner = MovementOwner::None;
                self.movement_sequence += 1;
            }
        } else {
            self.position = Point::new(
                self.interpolate(self.from.x, toward.x, length),
                self.interpolate(self.from.y, toward.y, length),
                self.interpolate(self.from.height, toward.height, length),
            );
        }
        self.last_movement_update_tick = tick;
        budget - used
    }
}

/// Spend the horizontal movement budget once per simulation tick.
pub fn advance(state: &mut MovementState, tick: i64) -> MovementAdvanceResult {
    advance_for(state, 1, tick)
}

/// Spend `ticks` simulation ticks of movement budget in one call. The per-tick
/// budget is kept integer-identical to repeated `advance` calls.
pub fn advance_for(state: &mut MovementState, ticks: u32, tick: i64) -> MovementAdvanceResult {
    let before = state.tile_position();
    let per_tick = state.speed_milli_tiles_per_second() / SERVER_TPS;
    let mut budget = per_tick.saturating_mul(ticks.min(i32::MAX as u32) as i32);
    while budget > 0 && state.is_moving() {
        budget = state.advance_edge(budget, tick);
    }
    MovementAdvanceResult {
        world_position: state.world_position(),
        tile_position: state.tile_position(),
        tile_changed: before != state.tile_position(),
        arrived: !state.is_moving(),
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;
    use std::path::Path;

    use super::*;
    use crate::game::services::movement::MovementPlanner;
    use crate::game::services::travel;

    fn island() -> NavigationMap {
        NavigationMap::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("maps/island.nav")).unwrap()
    }

    #[test]
    fn owner_priority_matches_the_java_table() {
        assert!(MovementOwner::can_override(
            MovementOwner::Manual,
            MovementOwner::Manual
        ));
        assert!(!MovementOwner::can_override(
            MovementOwner::Manual,
            MovementOwner::Forced
        ));
        assert!(!MovementOwner::can_override(
            MovementOwner::CombatChase,
            MovementOwner::Manual
        ));
    }

    #[test]
    fn island_clicks_are_planned_and_the_player_arrives() {
        let map = island();
        let spawn = map.nearest(map.spawn(), 750, 500);
        let mut state = MovementState::new(map.point(spawn), 4).unwrap();
        let mut planner = MovementPlanner::new(&map);
        for goal in [
            WorldPosition::new(-5250, 2750),
            WorldPosition::new(-2750, -9750),
            WorldPosition::new(10750, -750),
            WorldPosition::new(10750, 7250),
            WorldPosition::new(21000, -28000),
            WorldPosition::new(21000, 21000),
            WorldPosition::new(-6750, 5250),
        ] {
            assert!(planner.request_movement(&map, &mut state, MovementOwner::Manual, goal, 1));
            for _ in 0..20_000 {
                if !state.is_moving() {
                    break;
                }
                advance(&mut state, 1);
            }
            assert!(!state.is_moving());
            let cell = map.click_surface(goal);
            assert_eq!(state.position().horizontal(), map.point(cell).horizontal());
        }
        assert!(!planner.request_movement(
            &map,
            &mut state,
            MovementOwner::Manual,
            WorldPosition::new(65_000, 12_000),
            1
        ));
        assert!(map.click_surface(WorldPosition::new(65_000, 12_000)) < 0);
    }

    #[test]
    fn forced_route_accepts_a_mid_edge_start() {
        let map = island();
        let mut cells: HashMap<(i32, i32), (i32, i32)> = HashMap::new();
        for id in 0..map.size() {
            let point = map.point(id as i32);
            let cell = (
                point
                    .x
                    .div_euclid(crate::game::models::position::TILE_SCALE / 2),
                point
                    .y
                    .div_euclid(crate::game::models::position::TILE_SCALE / 2),
            );
            cells.insert(cell, (id as i32, point.height));
        }
        let (first, second, midpoint) = cells
            .iter()
            .find_map(|(&(cx, cy), &(first_id, first_height))| {
                for (dx, dy) in [(1, 0), (0, 1), (1, 1), (1, -1)] {
                    let neighbor = (cx + dx, cy + dy);
                    if let Some(&(second_id, second_height)) = cells.get(&neighbor)
                        && second_height != first_height
                    {
                        let first = map.point(first_id);
                        let second = map.point(second_id);
                        let midpoint = Point::new(
                            (first.x + second.x) / 2,
                            (first.y + second.y) / 2,
                            (first.height + second.height) / 2,
                        );
                        if map.surface(midpoint, 0) < 0
                            && travel::position_cell(&map, midpoint).is_some()
                        {
                            return Some((first, second, midpoint));
                        }
                    }
                }
                None
            })
            .expect("island has a slope between adjacent navigation cells");
        assert!(map.surface(midpoint, 0) < 0);
        let start = travel::position_cell(&map, midpoint).unwrap();
        let goal = map.nearest(map.spawn(), 750, 500);
        let budget = travel::route_budget(&map, start, goal);
        let mut planner = MovementPlanner::new(&map);
        let path = planner.filtered_route_cost(&map, midpoint, map.point(goal), budget, None, None);
        assert!(path.is_some_and(|path| !path.is_empty()));
    }

    #[test]
    fn batched_advance_matches_repeated_single_tick_advances() {
        let start = Point::new(0, 0, 0);
        let path = [start, Point::new(60, 0, 0), Point::new(2000, 0, 0)];
        let mut single = MovementState::new(start, 2).unwrap();
        single.start_moving_along(MovementOwner::Manual, &path, 0);
        let mut batched = single.clone();
        for tick in 1..=5 {
            advance(&mut single, tick);
        }
        let result = advance_for(&mut batched, 5, 5);
        assert_eq!(single.position(), batched.position());
        assert_eq!(
            single.snapshot_world_waypoints(),
            batched.snapshot_world_waypoints()
        );
        assert_eq!(single.progress, batched.progress);
        assert_eq!(single.owner(), batched.owner());
        assert!(!result.arrived);
    }

    #[test]
    fn speed_and_forced_multiplier_match_the_java_integer_math() {
        let map = island();
        let spawn = map.nearest(map.spawn(), 750, 500);
        let mut state = MovementState::new(map.point(spawn), 4).unwrap();
        assert_eq!(state.speed_milli_tiles_per_second(), 4000);
        assert!(advance(&mut state, 1).arrived);
    }
}
