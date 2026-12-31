use backend_v2::game::models::{
    movement::{MovementOwner::Manual, MovementState, advance},
    nav::{NavigationMap, Point},
    position::WorldPosition,
};
use backend_v2::game::services::movement::MovementPlanner;
use std::path::Path;

fn town() -> NavigationMap {
    NavigationMap::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("maps/town.nav")).unwrap()
}

fn point(map: &NavigationMap, x: i32, y: i32) -> Point {
    map.point(map.unique_surface(WorldPosition::new(x, y)))
}

#[test]
fn greenmarch_walks_follow_the_line_at_four_meters_per_second() {
    let map = town();
    let mut planner = MovementPlanner::new(&map);
    let mut from = point(&map, 250, 4250);
    let mut state = MovementState::new(from, 4).unwrap();
    for (x, y) in [(3250, 6250), (-1250, 5250), (-250, 5750), (250, 4250)] {
        let to = point(&map, x, y);
        let raw = planner.route(&map, Manual, from, to.horizontal()).unwrap();
        assert!(raw.len() > 2);
        assert!(planner.request_movement(&map, &mut state, Manual, to.horizontal(), 0));
        assert_eq!(state.snapshot_world_waypoints(), [to]);
        let length = (from.horizontal().distance_squared(to.horizontal()) as f64).sqrt();
        let ticks = (length / 40.).ceil() as i64;
        for tick in 1..=ticks {
            let step = advance(&mut state, tick);
            let p = step.world_position;
            let cross = (p.x - from.x) * (y - from.y) - (p.y - from.y) * (x - from.x);
            assert!(f64::from(cross.abs()) / length < 1.);
            assert_eq!(step.arrived, tick == ticks);
        }
        assert_eq!(state.position(), to);
        from = to;
    }
}

#[test]
fn smooth_detour_keeps_clear_of_a_station_and_its_corners() {
    let mut map = town();
    let from = point(&map, -1750, 4250);
    let to = point(&map, 4250, 4250);
    let station = map.unique_surface(WorldPosition::new(250, 4250));
    let mut blocked = vec![false; map.size()];
    blocked[station as usize] = true;
    map.set_blocked(blocked);
    assert!(!map.can_walk_segment(from, to));
    assert!(!map.can_walk_segment(point(&map, -250, 4250), point(&map, 750, 5250)));
    let mut planner = MovementPlanner::new(&map);
    let mut state = MovementState::new(from, 4).unwrap();
    let grid = planner.route(&map, Manual, from, to.horizontal()).unwrap();
    assert!(planner.request_movement(&map, &mut state, Manual, to.horizontal(), 0));
    let route = state.snapshot_world_waypoints();
    assert!(route.len() >= 2 && route.len() < grid.len() - 1);
    let mut last = from;
    for waypoint in route {
        assert!(map.can_walk_segment(last, waypoint));
        last = waypoint;
    }
    assert_eq!(last, to);
    for tick in 1..250 {
        if advance(&mut state, tick).arrived {
            break;
        }
        let p = state.position();
        assert!(p.x.abs_diff(250) >= 250 || p.y.abs_diff(4250) >= 250);
    }
    assert_eq!(state.position(), to);
}
