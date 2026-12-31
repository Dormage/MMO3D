use backend_v2::game::models::{
    movement::{MovementOwner, MovementState},
    nav::NavigationMap,
    position::WorldPosition,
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
            // A changed scenery footprint makes the original distance comparison
            // invalid. Every replacement still has a fixed grid distance limit.
            let limit = val(9) + 1;
            if row[6].is_empty() {
                assert_eq!(region, "graveyard", "{case}");
                assert!(row[7].is_empty(), "{case}");
            } else {
                assert!(limit < val(6), "{case}");
            }
            assert_ne!(a, b, "{case}");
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
                    length.round() as i32 <= limit,
                    "{case} {from:?} to {to:?} got {length} mm"
                );

                // The live click path may skip grid steps. Check every shortcut
                // against the same walls and require the exact destination.
                let mut last = map.point(start);
                let mut state = MovementState::new(last, 4).unwrap();
                assert!(
                    planner.request_movement(&map, &mut state, MovementOwner::Manual, to, 0),
                    "{case}"
                );
                let mut walked = 0.;
                for next in state.snapshot_world_waypoints() {
                    assert!(
                        map.can_walk_segment(last, next),
                        "{case} {last:?} to {next:?}"
                    );
                    walked += f64::from(last.x - next.x).hypot(f64::from(last.y - next.y));
                    last = next;
                }
                assert_eq!(last.horizontal(), to, "{case}");
                assert!(
                    walked <= length + 0.001,
                    "{case} walked {walked} mm vs {length} mm"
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
        ("graveyard", (-82250, -30750), (-77750, -30750)),
    ] {
        let map = NavigationMap::load(
            &Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("maps/{region}.nav")),
        )
        .unwrap();
        if region == "graveyard" {
            // The former clearing start, shortcut through the graves (023)
            // and goal inside the large tree (045) must stay excluded.
            for (x, z) in [(-82750, -30750), (-40750, -19750), (67750, 117750)] {
                assert!(
                    map.click_surface(WorldPosition::new(x, z)) < 0,
                    "scenery at {x},{z}"
                );
            }
        }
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
