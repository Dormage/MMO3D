//! Movement requests planned on the simulation thread.

use crate::game::models::movement::{MovementOwner, MovementState};
use crate::game::models::nav::NavigationMap;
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
        let Some(path) = self.route(map, owner, state.anchor(), destination) else {
            return false;
        };
        state.start_moving_along(owner, &path, tick);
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

    /// Plan a route without mutating the movement state. Monster AI stores its
    /// movement next to the combatant, so the planner only supplies waypoints.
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
