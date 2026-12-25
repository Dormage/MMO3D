//! Read-only audit helper: route candidate pairs with the production planner.
//! Usage: cargo run --release --example nav_audit -- <region> <cases.json> <out.json>

use backend_v2::game::models::movement::MovementOwner;
use backend_v2::game::models::nav::{NavigationMap, Point};
use backend_v2::game::models::position::WorldPosition;
use backend_v2::game::services::movement::MovementPlanner;
use std::path::PathBuf;

#[derive(serde::Deserialize)]
struct Audit {
    cases: Vec<Case>,
}
#[derive(serde::Deserialize)]
struct Case {
    cluster: i32,
    a_pos: [f64; 3],
    b_pos: [f64; 3],
}

fn main() -> anyhow::Result<()> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        anyhow::bail!("usage: nav_audit <region> <cases.json> <out.json>");
    }
    let region = &args[1];
    let input: Audit = serde_json::from_str(&std::fs::read_to_string(&args[2])?)?;
    let nav_path = std::env::var_os("NAV_AUDIT_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("maps"))
        .join(format!("{region}.nav"));
    let map = NavigationMap::load(&nav_path)?;
    let mut planner = MovementPlanner::new(&map);
    let mut out = Vec::new();
    for case in input.cases {
        let mm = |m: f64| (m * 1000.).round() as i32;
        let [x, y, h] = case.a_pos.map(mm);
        let original = Point::new(x, y, h);
        let start = map.unique_surface(original.horizontal());
        let from = if start >= 0 {
            map.point(start)
        } else {
            original
        };
        let destination = WorldPosition::new(mm(case.b_pos[0]), mm(case.b_pos[1]));
        let route = planner.route(&map, MovementOwner::Manual, from, destination);
        let points: Vec<Vec<i32>> = route
            .unwrap_or_default()
            .into_iter()
            .map(|p| vec![p.x, p.y, p.height])
            .collect();
        out.push(serde_json::json!({
            "cluster": case.cluster,
            "a": [from.x, from.y, from.height],
            "b": [destination.x, destination.y],
            "route": points,
        }));
    }
    std::fs::write(&args[3], serde_json::to_string(&out)?)?;
    println!("{} routes, region {}", out.len(), region);
    Ok(())
}
