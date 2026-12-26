use backend_v2::game::models::{
    movement::MovementOwner, nav::NavigationMap, position::WorldPosition,
};
use backend_v2::game::services::movement::MovementPlanner;
use std::path::Path;

#[test]
fn lantern_deep_chambers_and_pool_boundaries() {
    let map =
        NavigationMap::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("maps/cave2.nav")).unwrap();
    assert_eq!(map.walkable_surfaces().len(), map.size());
    let mut planner = MovementPlanner::new(&map);
    let cell = |(x, z)| WorldPosition::new(x * 1000 + 250, z * 1000 + 250);
    let rooms = [
        (0, -115),
        (-115, 0),
        (-98, -93),
        (-54, -88),
        (-5, -73),
        (48, -98),
        (99, -90),
        (-85, -47),
        (-38, -39),
        (37, -44),
        (87, -35),
        (-61, 4),
        (0, 0),
        (51, 7),
        (103, 9),
        (-99, 49),
        (-43, 53),
        (12, 48),
        (76, 52),
        (-87, 96),
        (-16, 98),
        (42, 94),
        (99, 103),
    ];
    for a in rooms {
        let start = map.unique_surface(cell(a));
        assert!(start >= 0, "{a:?}");
        for b in rooms {
            if a == b {
                continue;
            }
            let route = planner
                .route(&map, MovementOwner::Manual, map.point(start), cell(b))
                .unwrap_or_else(|| panic!("{a:?} to {b:?}"));
            assert_eq!(route.last().unwrap().horizontal(), cell(b));
            for pair in route.windows(2) {
                assert!(map.can_step(map.surface(pair[0], 0), map.surface(pair[1], 0)));
            }
        }
    }
    for pool in [
        (-12, -77),
        (-63, -5),
        (107, -89),
        (10, 4),
        (-95, 98),
        (68, 53),
        (6, 54),
        (-11, 106),
    ] {
        assert!(map.unique_surface(cell(pool)) < 0, "{pool:?}");
    }
}
