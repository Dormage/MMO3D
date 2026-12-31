//! Movement requests planned on the simulation thread.

use crate::game::models::movement::{MovementOwner, MovementState};
use crate::game::models::nav::{NavigationMap, Point};
use crate::game::models::position::WorldPosition;
use crate::game::services::pathfinder::MovementPathfinder;
use crate::game::services::travel::POSITION_HEIGHT_TOLERANCE;

/// One reusable A* workspace per region on the game thread.
pub struct MovementPlanner {
    finder: MovementPathfinder,
}

impl MovementPlanner {
    pub fn new(map: &NavigationMap) -> Self {
        Self {
            finder: MovementPathfinder::new(map),
        }
    }

    pub fn request_movement(
        &mut self,
        map: &NavigationMap,
        state: &mut MovementState,
        owner: MovementOwner,
        destination: WorldPosition,
        tick: i64,
    ) -> bool {
        if !MovementOwner::can_override(owner, state.owner()) {
            return false;
        }
        self.plan(map, state, owner, destination, tick)
    }

    /// Explicit gathering clicks have manual priority, but the approach stays
    /// cancellable by the same rules as other automatic pursuits.
    pub fn approach_resource(
        &mut self,
        map: &NavigationMap,
        state: &mut MovementState,
        destination: WorldPosition,
        tick: i64,
    ) -> bool {
        if !MovementOwner::can_override(MovementOwner::Manual, state.owner()) {
            return false;
        }
        self.plan(map, state, MovementOwner::CombatChase, destination, tick)
    }

    fn plan(
        &mut self,
        map: &NavigationMap,
        state: &mut MovementState,
        owner: MovementOwner,
        destination: WorldPosition,
        tick: i64,
    ) -> bool {
        let Some(anchor) = state.navigation_anchor(map) else {
            return false;
        };
        if owner == MovementOwner::Manual {
            let from = state.position();
            let goal = map.click_surface(destination);
            if goal < 0 || map.is_blocked(goal) {
                return false;
            }
            let target = map.point(goal);
            // No search or cell-center detour for a clear click, including
            // redirects while the player is still traversing a long segment.
            if map.can_walk_segment(from, target) {
                let route = (from != target).then_some(target);
                state.start_moving_fresh(owner, route.as_slice(), tick);
                return true;
            }
        }
        let Some(path) = self.route(map, owner, anchor, destination) else {
            return false;
        };
        if owner == MovementOwner::Manual {
            let route = smooth_walk(map, state.position(), &path);
            state.start_moving_fresh(owner, &route, tick);
        } else if state.on_grid_edge(map) {
            state.start_moving_along(owner, &path, tick);
        } else {
            // A chase after a stopped long walk rejoins the local grid.
            state.start_moving_fresh(owner, &path, tick);
        }
        true
    }

    /// Monster routes use the old population's 750 mm nearest-point search
    /// and 500 mm height tolerance instead of the strict click surface.
    pub fn route_near(
        &mut self,
        map: &NavigationMap,
        from: crate::game::models::nav::Point,
        destination: crate::game::models::nav::Point,
        radius: i32,
        tolerance: i32,
    ) -> Option<Vec<crate::game::models::nav::Point>> {
        let goal = map.nearest(destination, radius, tolerance);
        if goal < 0 {
            return None;
        }
        let start = map.surface(from, 0);
        let budget = if map.region() == "dragon_lair" {
            i32::try_from(map.size().saturating_mul(4)).unwrap_or(i32::MAX)
        } else {
            2500
        };
        let path = self.finder.find_path(map, start, goal, budget);
        (!path.is_empty()).then_some(path)
    }

    /// A filtered route over an arbitrary start and goal. The monster detour
    /// supplies the same body and home predicates as Java.
    pub fn filtered_route(
        &mut self,
        map: &NavigationMap,
        from: crate::game::models::nav::Point,
        goal: crate::game::models::nav::Point,
        budget: i32,
        blocked: Option<&dyn Fn(&crate::game::models::nav::Point) -> bool>,
        in_range: Option<&dyn Fn(&crate::game::models::nav::Point) -> bool>,
    ) -> Option<Vec<crate::game::models::nav::Point>> {
        let start = map.surface(from, 0);
        let destination = map.surface(goal, 0);
        let path =
            self.finder
                .find_path_filtered(map, start, destination, budget, blocked, in_range);
        (!path.is_empty()).then_some(path)
    }

    /// Java forced-movement route with a maximum accumulated path cost.
    pub fn filtered_route_cost(
        &mut self,
        map: &NavigationMap,
        from: crate::game::models::nav::Point,
        goal: crate::game::models::nav::Point,
        max_path_cost: i32,
        blocked: Option<&dyn Fn(&crate::game::models::nav::Point) -> bool>,
        in_range: Option<&dyn Fn(&crate::game::models::nav::Point) -> bool>,
    ) -> Option<Vec<crate::game::models::nav::Point>> {
        let start = map.surface(from, POSITION_HEIGHT_TOLERANCE);
        let destination = map.surface(goal, 0);
        let path = self.finder.find_path_filtered_cost(
            map,
            start,
            destination,
            max_path_cost,
            blocked,
            in_range,
        );
        (!path.is_empty()).then_some(path)
    }

    /// Raw adjacent grid steps for the fallback search, navigation audits
    /// and AI. Only manual player movement shortcuts these steps.
    pub fn route(
        &mut self,
        map: &NavigationMap,
        owner: MovementOwner,
        from: crate::game::models::nav::Point,
        destination: WorldPosition,
    ) -> Option<Vec<crate::game::models::nav::Point>> {
        let goal = if owner == MovementOwner::Manual {
            map.click_surface(destination)
        } else {
            map.unique_surface(destination)
        };
        if goal < 0 || map.is_blocked(goal) {
            return None;
        }
        let start = map.surface(from, 0);
        let path = self.finder.find_path(map, start, goal, 100_000);
        (!path.is_empty()).then_some(path)
    }
}

/// Skip visible stretches of the grid path. Probe exponentially
/// before refining the last successful span, avoiding a scan back from the
/// destination for every turn on a winding route. Always retain a legal
/// A* step when no shortcut exists.
fn smooth_walk(map: &NavigationMap, mut from: Point, path: &[Point]) -> Vec<Point> {
    let mut route = Vec::new();
    let mut first = usize::from(from == path[0]);
    while first < path.len() {
        let mut best = first;
        let mut probe = first + 1;
        while probe < path.len() && map.can_walk_segment(from, path[probe]) {
            best = probe;
            probe = first + 2 * (probe - first);
        }
        let mut limit = probe.min(path.len());
        while best + 1 < limit {
            let mid = best + (limit - best) / 2;
            if map.can_walk_segment(from, path[mid]) {
                best = mid;
            } else {
                limit = mid;
            }
        }
        from = path[best];
        route.push(from);
        first = best + 1;
    }
    route
}
