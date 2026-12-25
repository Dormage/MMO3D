//! Reusable octile A* workspace over an immutable navigation map.

use std::cmp::Ordering;
use std::collections::BinaryHeap;

use crate::game::models::nav::{NavigationMap, Point};

#[derive(Debug, Clone, Copy)]
struct OpenNode {
    id: i32,
    cost: i32,
    heuristic: i32,
}

impl OpenNode {
    fn score(&self) -> i32 {
        self.cost + self.heuristic
    }
}

impl PartialEq for OpenNode {
    fn eq(&self, other: &Self) -> bool {
        self.score() == other.score() && self.heuristic == other.heuristic && self.id == other.id
    }
}

impl Eq for OpenNode {}

impl Ord for OpenNode {
    fn cmp(&self, other: &Self) -> Ordering {
        other
            .score()
            .cmp(&self.score())
            .then_with(|| other.heuristic.cmp(&self.heuristic))
            .then_with(|| other.id.cmp(&self.id))
    }
}

impl PartialOrd for OpenNode {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

/// Reusable octile A* workspace, matching the Java `MovementPathfinder`.
pub struct MovementPathfinder {
    cost: Vec<i32>,
    previous: Vec<i32>,
    seen: Vec<u32>,
    generation: u32,
    open: BinaryHeap<OpenNode>,
}

impl MovementPathfinder {
    pub fn new(map: &NavigationMap) -> Self {
        Self {
            cost: vec![0; map.size()],
            previous: vec![-1; map.size()],
            seen: vec![0; map.size()],
            generation: 0,
            open: BinaryHeap::new(),
        }
    }

    fn octile(map: &NavigationMap, a: i32, b: i32) -> i32 {
        let dx = (map.column(a) - map.column(b)).abs();
        let dy = (map.row(a) - map.row(b)).abs();
        10 * dx.max(dy) + 4 * dx.min(dy)
    }

    pub fn find_path(
        &mut self,
        map: &NavigationMap,
        start: i32,
        destination: i32,
        budget: i32,
    ) -> Vec<Point> {
        self.find_path_filtered(map, start, destination, budget, None, None)
    }

    pub fn find_path_filtered(
        &mut self,
        map: &NavigationMap,
        start: i32,
        destination: i32,
        budget: i32,
        blocked: Option<&dyn Fn(&Point) -> bool>,
        in_range: Option<&dyn Fn(&Point) -> bool>,
    ) -> Vec<Point> {
        self.search(
            map,
            start,
            destination,
            Some(budget),
            None,
            blocked,
            in_range,
        )
    }

    /// Java `MovementPathfinder.aStar` limits the accumulated path cost instead
    /// of the number of expanded nodes. Forced Kite and Blood Rush routes use
    /// that rule so detours fail at the same distance as the Java server.
    pub fn find_path_filtered_cost(
        &mut self,
        map: &NavigationMap,
        start: i32,
        destination: i32,
        max_path_cost: i32,
        blocked: Option<&dyn Fn(&Point) -> bool>,
        in_range: Option<&dyn Fn(&Point) -> bool>,
    ) -> Vec<Point> {
        self.search(
            map,
            start,
            destination,
            None,
            Some(max_path_cost),
            blocked,
            in_range,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn search(
        &mut self,
        map: &NavigationMap,
        start: i32,
        destination: i32,
        budget: Option<i32>,
        max_path_cost: Option<i32>,
        blocked: Option<&dyn Fn(&Point) -> bool>,
        in_range: Option<&dyn Fn(&Point) -> bool>,
    ) -> Vec<Point> {
        if start < 0
            || destination < 0
            || start as usize >= map.size()
            || destination as usize >= map.size()
            || budget.is_some_and(|budget| budget < 1)
            || max_path_cost.is_some_and(|cost| cost < 0)
        {
            return Vec::new();
        }
        self.generation = self.generation.wrapping_add(1);
        if self.generation == 0 {
            self.seen.fill(0);
            self.generation = 1;
        }
        let generation = self.generation;
        self.open.clear();
        self.cost[start as usize] = 0;
        self.previous[start as usize] = -1;
        self.seen[start as usize] = generation;
        self.open.push(OpenNode {
            id: start,
            cost: 0,
            heuristic: Self::octile(map, start, destination),
        });
        let mut remaining = budget.unwrap_or(i32::MAX);
        while !self.open.is_empty() && (budget.is_none() || remaining > 0) {
            if budget.is_some() {
                remaining -= 1;
            }
            let node = self.open.pop().expect("non-empty heap");
            let id = node.id;
            if self.cost[id as usize] != node.cost {
                continue;
            }
            if max_path_cost.is_some_and(|limit| node.cost > limit) {
                continue;
            }
            if id == destination
                || (id != start && in_range.is_some_and(|predicate| predicate(&map.point(id))))
            {
                let mut path = Vec::new();
                let mut current = id;
                while current >= 0 {
                    path.push(map.point(current));
                    current = self.previous[current as usize];
                }
                path.reverse();
                return path;
            }
            for d in 0..8 {
                let next = map.neighbor(id, d);
                if next < 0 {
                    continue;
                }
                let candidate = self.cost[id as usize] + if d < 4 { 10 } else { 14 };
                if max_path_cost.is_some_and(|limit| candidate > limit) {
                    continue;
                }
                if self.seen[next as usize] == generation && self.cost[next as usize] <= candidate {
                    continue;
                }
                if blocked.is_some_and(|predicate| predicate(&map.point(next))) {
                    continue;
                }
                self.seen[next as usize] = generation;
                self.cost[next as usize] = candidate;
                self.previous[next as usize] = id;
                self.open.push(OpenNode {
                    id: next,
                    cost: candidate,
                    heuristic: Self::octile(map, next, destination),
                });
            }
        }
        Vec::new()
    }
}
