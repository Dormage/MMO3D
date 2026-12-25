//! Pairwise road links shared with the Godot client via `data/road_portals.json`.
//!
//! The existing links are active travel routes. The future Cave 2 links are
//! stored separately in the JSON and are deliberately not loaded until that map
//! and its sockets exist.

use std::collections::HashMap;

use anyhow::{Context, ensure};
use serde::Deserialize;

use crate::game::models::nav::Point;

const FILE: &str = include_str!("../../../data/road_portals.json");

#[derive(Debug, Clone)]
pub struct Endpoint {
    pub region: String,
    pub position: Point,
    pub approach: Point,
}

#[derive(Debug, Clone)]
pub struct Link {
    pub id: String,
    pub a: Endpoint,
    pub b: Endpoint,
}

#[derive(Deserialize)]
struct RawFile {
    portals: HashMap<String, RawPortal>,
    links: Vec<RawLink>,
}

#[derive(Deserialize)]
struct RawPortal {
    region: String,
    #[serde(default)]
    position: Option<[f64; 3]>,
    #[serde(default)]
    approach: Option<[f64; 3]>,
    #[serde(default)]
    future: bool,
}

#[derive(Deserialize)]
struct RawLink {
    id: String,
    a: String,
    b: String,
}

fn point(value: [f64; 3]) -> Point {
    Point::new(
        (value[0] * 1000.0).round() as i32,
        (value[2] * 1000.0).round() as i32,
        (value[1] * 1000.0).round() as i32,
    )
}

pub fn load() -> anyhow::Result<Vec<Link>> {
    let raw: RawFile = serde_json::from_str(FILE).context("parsing data/road_portals.json")?;
    let mut links = Vec::new();
    for link in raw.links {
        let a = raw
            .portals
            .get(&link.a)
            .with_context(|| format!("{}: unknown portal {}", link.id, link.a))?;
        let b = raw
            .portals
            .get(&link.b)
            .with_context(|| format!("{}: unknown portal {}", link.id, link.b))?;
        // Future portals have no position until Cave 2 is authored. They are
        // listed under future_links, not links, but keep this guard explicit.
        if a.future || b.future {
            continue;
        }
        let a_position = a
            .position
            .with_context(|| format!("{}: portal {} has no position", link.id, link.a))?;
        let a_approach = a
            .approach
            .with_context(|| format!("{}: portal {} has no approach", link.id, link.a))?;
        let b_position = b
            .position
            .with_context(|| format!("{}: portal {} has no position", link.id, link.b))?;
        let b_approach = b
            .approach
            .with_context(|| format!("{}: portal {} has no approach", link.id, link.b))?;
        ensure!(
            a.region != b.region,
            "{}: road link connects {} to itself",
            link.id,
            a.region
        );
        links.push(Link {
            id: link.id,
            a: Endpoint {
                region: a.region.clone(),
                position: point(a_position),
                approach: point(a_approach),
            },
            b: Endpoint {
                region: b.region.clone(),
                position: point(b_position),
                approach: point(b_approach),
            },
        });
    }
    ensure!(
        !links.is_empty(),
        "data/road_portals.json has no active links"
    );
    Ok(links)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loads_the_ten_existing_links_and_swapped_cave_pairings() {
        let links = load().unwrap();
        assert_eq!(links.len(), 10);
        let island_pines = links.iter().find(|link| link.id == "island-pines").unwrap();
        assert_eq!(island_pines.a.region, "island");
        assert_eq!(island_pines.b.region, "pines");
        let wetlands_ruins = links
            .iter()
            .find(|link| link.id == "ruins2-wetlands")
            .unwrap();
        assert_eq!(wetlands_ruins.a.region, "ruins2");
        assert_eq!(wetlands_ruins.b.region, "wetlands");
        assert!(links.iter().all(|link| link.id != "ruins2-island"));
    }
}
