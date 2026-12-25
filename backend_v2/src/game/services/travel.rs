//! Tile stepping and approach planning shared by forced movement.

use crate::game::models::nav::{NavigationMap, Point};
use crate::game::models::position::{Position, TILE_SCALE, WorldPosition, search_radius_tiles};

const QUARTER_TILE: i32 = TILE_SCALE / 4;
const THREE_QUARTER_TILE: i32 = TILE_SCALE * 3 / 4;
pub(crate) const POSITION_HEIGHT_TOLERANCE: i32 = 500;

/// Resolve a point that may sit halfway along a movement edge. The exact nav
/// cell check rejects the interpolated height, while Java pathing uses the
/// current tile and does not inspect height at all.
pub fn position_cell(map: &NavigationMap, point: Point) -> Option<i32> {
    let cell = map.surface(point, POSITION_HEIGHT_TOLERANCE);
    (cell >= 0).then_some(cell)
}

/// Tile-level direction, matching Java `WorldPosition.tilePosition`.
pub fn tile_direction(from: Point, to: Point) -> (i32, i32) {
    let from = from.horizontal().tile_position();
    let to = to.horizontal().tile_position();
    ((to.x - from.x).signum(), (to.y - from.y).signum())
}

/// One 1m tile step per entry. The navigation grid is 0.5m, so the returned
/// waypoint is the walkable navigation cell in each destination tile. Only the
/// destination tile's walkability is checked, matching Java `canKnockInto`,
/// `canBlinkInto`, and `canDashInto`.
pub fn step_points(
    map: &NavigationMap,
    from: Point,
    direction: (i32, i32),
    tiles: i32,
    blocked: impl Fn(&Point) -> bool,
) -> Vec<Point> {
    if direction == (0, 0) || tiles <= 0 {
        return Vec::new();
    }
    let mut path = Vec::with_capacity(tiles as usize);
    let mut point = from;
    let mut tile = point.horizontal().tile_position();
    for _ in 0..tiles {
        tile = Position::new(tile.x + direction.0, tile.y + direction.1);
        let Some(next) = walkable_cell_in_tile(map, tile, point.height, point) else {
            break;
        };
        if blocked(&next) {
            break;
        }
        path.push(next);
        point = next;
    }
    path
}

/// Java `MaintainCombatChaseEvent.chooseApproachDestination`. The search uses
/// 1m tiles, then maps the chosen tile to a walkable navigation cell.
pub fn approach_destination(
    map: &NavigationMap,
    player: Point,
    target: Point,
    range_milli_tiles: i32,
) -> Option<Point> {
    let player_tile = player.horizontal().tile_position();
    let target_tile = target.horizontal().tile_position();
    if tiles_in_range(player_tile, target_tile, range_milli_tiles) {
        let cell = position_cell(map, player)?;
        return Some(map.point(cell));
    }

    let radius = search_radius_tiles(range_milli_tiles);
    let mut best: Option<(i32, Point)> = None;
    for dy in -radius..=radius {
        for dx in -radius..=radius {
            let tile = Position::new(target_tile.x + dx, target_tile.y + dy);
            if !tiles_in_range(tile, target_tile, range_milli_tiles) {
                continue;
            }
            let Some(point) = walkable_cell_in_tile(map, tile, target.height, player) else {
                continue;
            };
            let distance = (tile.x - player_tile.x).abs() + (tile.y - player_tile.y).abs();
            if best.is_none_or(|(best_distance, _)| distance < best_distance) {
                best = Some((distance, point));
            }
        }
    }
    best.map(|(_, point)| point)
}

pub fn tiles_in_range(player: Position, target: Position, range_milli_tiles: i32) -> bool {
    let player = WorldPosition::center_of_tile(player);
    let target = WorldPosition::center_of_tile(target);
    player.distance_squared(target) <= i64::from(range_milli_tiles) * i64::from(range_milli_tiles)
}

fn walkable_cell_in_tile(
    map: &NavigationMap,
    tile: Position,
    height: i32,
    prefer: Point,
) -> Option<Point> {
    let base_x = tile.x * TILE_SCALE;
    let base_y = tile.y * TILE_SCALE;
    let candidates = [
        Point::new(base_x + QUARTER_TILE, base_y + QUARTER_TILE, height),
        Point::new(base_x + THREE_QUARTER_TILE, base_y + QUARTER_TILE, height),
        Point::new(base_x + QUARTER_TILE, base_y + THREE_QUARTER_TILE, height),
        Point::new(
            base_x + THREE_QUARTER_TILE,
            base_y + THREE_QUARTER_TILE,
            height,
        ),
    ];
    let prefer = prefer.horizontal();
    let mut best: Option<(i64, Point)> = None;
    for candidate in candidates {
        let cell = map.surface(candidate, POSITION_HEIGHT_TOLERANCE);
        if cell < 0 {
            continue;
        }
        let point = map.point(cell);
        let distance = point.horizontal().distance_squared(prefer);
        if best.is_none_or(|(best_distance, _)| distance < best_distance) {
            best = Some((distance, point));
        }
    }
    best.map(|(_, point)| point)
}

/// Java `MovementPathfinder` A* cost budget `max(240, octile * 3)` in 1m tile
/// cost units. Navigation cells are half a tile, so the same limit is
/// `max(480, octile * 6)` in navigation-cell cost units.
pub fn route_budget(map: &NavigationMap, from: i32, to: i32) -> i32 {
    let from_x = map.column(from).div_euclid(2);
    let from_y = map.row(from).div_euclid(2);
    let to_x = map.column(to).div_euclid(2);
    let to_y = map.row(to).div_euclid(2);
    let dx = (from_x - to_x).abs();
    let dy = (from_y - to_y).abs();
    let octile = 10 * dx.max(dy) + 4 * dx.min(dy);
    (octile * 6).max(480)
}

pub fn path_distance(start: Point, path: &[Point]) -> f64 {
    let mut current = start.horizontal();
    let mut total = 0.0;
    for point in path {
        let next = point.horizontal();
        let dx = f64::from(next.x - current.x);
        let dy = f64::from(next.y - current.y);
        total += dx.hypot(dy);
        current = next;
    }
    total
}

/// Java `estimateArrivalMs` rounded into simulation ticks.
pub fn arrival_ticks(total_distance: f64, budget_per_tick: i32) -> u64 {
    if budget_per_tick <= 0 || total_distance <= 0.0 {
        return 0;
    }
    let ticks = (total_distance / f64::from(budget_per_tick)).ceil() as u64;
    ticks.max(1)
}

pub fn tile_key(point: Point) -> (i32, i32) {
    let tile = point.horizontal().tile_position();
    (tile.x, tile.y)
}
