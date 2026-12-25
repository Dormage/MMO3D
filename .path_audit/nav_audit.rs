//! Read-only audit helper: route candidate pairs with the production planner.
//! Usage: cargo run --release --example nav_audit -- <region> <cases.json> <out.json>

use backend_v2::game::models::movement::MovementOwner;
use backend_v2::game::models::nav::{NavigationMap, Point};
use backend_v2::game::models::position::WorldPosition;
use backend_v2::game::services::movement::MovementPlanner;
use std::path::PathBuf;

fn main() -> anyhow::Result<()> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        anyhow::bail!("usage: nav_audit <region> <cases.json> <out.json>");
    }
    let region = &args[1];
    let input: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&args[2])?)?;
    let nav_path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("maps")
        .join(format!("{region}.nav"));
    let map = NavigationMap::load(&nav_path)?;
    let mut planner = MovementPlanner::new(&map);
    let mut out = Vec::new();
    for case in input["cases"].as_array().cloned().unwrap_or_default() {
        let a = &case["a_pos"];
        let b = &case["b_pos"];
        let from = Point::new(
            (a[0].as_f64().unwrap() * 1000.0).round() as i32,
            (a[1].as_f64().unwrap() * 1000.0).round() as i32,
            (a[2].as_f64().unwrap() * 1000.0).round() as i32,
        );
        let destination = WorldPosition::new(
            (b[0].as_f64().unwrap() * 1000.0).round() as i32,
            (b[1].as_f64().unwrap() * 1000.0).round() as i32,
        );
        let route = planner.route(&map, MovementOwner::Manual, from, destination);
        let points: Vec<Vec<i32>> = route
            .unwrap_or_default()
            .into_iter()
            .map(|p| vec![p.x, p.y, p.height])
            .collect();
        out.push(serde_json::json!({
            "cluster": case["cluster"],
            "a": [from.x, from.y, from.height],
            "b": [destination.x, destination.y],
            "route": points,
        }));
    }
    std::fs::write(&args[3], serde_json::to_string(&out)?)?;
    println!("{} routes, region {}", out.len(), region);
    Ok(())
}
