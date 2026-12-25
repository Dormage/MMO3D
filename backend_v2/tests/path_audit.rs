use backend_v2::game::models::{
    movement::MovementOwner, nav::NavigationMap, position::WorldPosition,
};
use backend_v2::game::services::movement::MovementPlanner;
use std::{collections::BTreeMap, path::Path};

#[test]
fn audited_walks_remain_connected_without_detours() {
    let mut regions = BTreeMap::<_, Vec<_>>::new();
    for line in include_str!("path_audit.csv").lines().skip(1) {
        let fields: Vec<_> = line.split(',').collect();
        regions.entry(fields[1]).or_default().push(fields);
    }
    assert_eq!(regions.len(), 9);
    let mut count = 0;
    for (region, cases) in regions {
        let map = NavigationMap::load(
            &Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("maps/{region}.nav")),
        )
        .unwrap();
        assert_eq!(map.walkable_surfaces().len(), map.size(), "{region}");
        let mut planner = MovementPlanner::new(&map);
        for row in cases {
            let case = row[0];
            let val = |i: usize| row[i].parse::<i32>().unwrap();
            let a = WorldPosition::new(val(2), val(3));
            let b = WorldPosition::new(val(4), val(5));
            for (from, to) in [(a, b), (b, a)] {
                let start = map.unique_surface(from);
                assert!(start >= 0, "{case} start");
                let route = planner
                    .route(&map, MovementOwner::Manual, map.point(start), to)
                    .expect(case);
                assert_eq!(route.first().unwrap().horizontal(), from, "{case}");
                assert_eq!(route.last().unwrap().horizontal(), to, "{case}");
                let mut length = 0.;
                for pair in route.windows(2) {
                    let [p, q] = [pair[0], pair[1]];
                    assert!(
                        map.can_step(map.surface(p, 0), map.surface(q, 0)),
                        "{case} {p:?} to {q:?}"
                    );
                    length += f64::from(p.x - q.x).hypot(f64::from(p.y - q.y));
                }
                assert!(
                    length.round() as i32 <= val(9) + 1 && length < val(6) as f64,
                    "{case} {from:?} to {to:?} got {length} mm"
                );
            }
            count += 1;
        }
    }
    assert_eq!(count, 479);
}

#[test]
fn isolated_ground_and_cottage_interiors() {
    for (region, from, to) in [
        ("desert", (-33750, 26250), (-42750, 21750)),
        ("graveyard", (-82750, -30750), (-77750, -30750)),
    ] {
        let map = NavigationMap::load(
            &Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("maps/{region}.nav")),
        )
        .unwrap();
        let start = map.unique_surface(WorldPosition::new(from.0, from.1));
        assert!(start >= 0);
        let goal = WorldPosition::new(to.0, to.1);
        let route = MovementPlanner::new(&map)
            .route(&map, MovementOwner::Manual, map.point(start), goal)
            .expect(region);
        assert_eq!(route.last().unwrap().horizontal(), goal);
    }
    let map =
        NavigationMap::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("maps/pines.nav")).unwrap();
    // Generated closed cottages in tools/pines.py
    for (x, z) in [
        (-83, -77),
        (-104, -63),
        (-96, -9),
        (-83, 54),
        (30, 88),
        (82, 64),
        (100, 48),
        (86, -71),
        (14, -94),
    ] {
        assert!(
            map.click_surface(WorldPosition::new(x * 1000, z * 1000)) < 0,
            "inside cottage at {x},{z}"
        );
    }
}
