//! Static spawn polygons shared by the monster and resource editors.
//!
//! Indices refer to the ordered site list for a species, never to live actor
//! IDs. Validation messages and the JSON shape match the Java dashboard.

use std::collections::{HashMap, HashSet};

use serde::{Deserialize, Serialize};

use crate::game::models::nav::Point;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SpawnArea {
    #[serde(default)]
    pub id: i32,
    #[serde(default)]
    pub species: Option<String>,
    #[serde(default)]
    pub vertices: Option<Vec<Option<Vec<f64>>>>,
    #[serde(default)]
    pub indices: Option<Vec<i32>>,
    #[serde(default)]
    pub count: i32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Pool {
    pub id: i32,
    pub points: Vec<Point>,
    pub count: i32,
}

/// Spawn points of one layer, which stay more than 2 m apart. Points are
/// filed in 2 m cells, so a map can hold any number of them.
#[derive(Debug, Default)]
pub struct Spacing {
    cells: HashMap<(i32, i32), Vec<Point>>,
}

impl Spacing {
    const GAP: i32 = 2000;

    /// Add a point. False when another one is too close.
    pub fn take(&mut self, point: Point) -> bool {
        let (x, y) = (point.x.div_euclid(Self::GAP), point.y.div_euclid(Self::GAP));
        let close = |other: &Point| {
            let apart = [
                point.x - other.x,
                point.y - other.y,
                point.height - other.height,
            ];
            let squared: i64 = apart.iter().map(|side| i64::from(*side).pow(2)).sum();
            squared <= i64::from(Self::GAP).pow(2)
        };
        for i in x - 1..=x + 1 {
            for j in y - 1..=y + 1 {
                if self
                    .cells
                    .get(&(i, j))
                    .is_some_and(|points| points.iter().any(close))
                {
                    return false;
                }
            }
        }
        self.cells.entry((x, y)).or_default().push(point);
        true
    }
}

impl SpawnArea {
    /// Validate a layer's polygons. `None` keeps pre-polygon layouts valid.
    pub fn validate(
        input: Option<&[Option<SpawnArea>]>,
        types: &HashSet<String>,
    ) -> Result<Vec<SpawnArea>, String> {
        let Some(input) = input else {
            return Ok(Vec::new());
        };
        if input.len() > 128 {
            return Err("At most 128 polygons per layer.".to_string());
        }
        let mut ids = HashSet::new();
        let mut result = Vec::with_capacity(input.len());
        for area in input {
            let Some(area) = area else {
                return Err("Invalid polygon, species or active limit.".to_string());
            };
            let valid = area.id >= 1
                && ids.insert(area.id)
                && area
                    .species
                    .as_ref()
                    .is_some_and(|species| types.contains(species))
                && area
                    .vertices
                    .as_ref()
                    .is_some_and(|vertices| (3..=128).contains(&vertices.len()))
                && area
                    .indices
                    .as_ref()
                    .is_some_and(|indices| !indices.is_empty())
                && area.count >= 0
                && area
                    .indices
                    .as_ref()
                    .is_some_and(|indices| area.count <= indices.len() as i32);
            if !valid {
                return Err("Invalid polygon, species or active limit.".to_string());
            }
            area.shape()?;
            result.push(area.clone());
        }
        Ok(result)
    }

    pub(crate) fn shape(&self) -> Result<Vec<[f64; 2]>, String> {
        let vertices = self
            .vertices
            .as_ref()
            .ok_or_else(|| "Invalid polygon vertex.".to_string())?;
        let mut points = Vec::with_capacity(vertices.len());
        for vertex in vertices {
            let Some(vertex) = vertex else {
                return Err("Invalid polygon vertex.".to_string());
            };
            if vertex.len() != 2 || !(vertex[0].abs() <= 500.0 && vertex[1].abs() <= 500.0) {
                return Err("Invalid polygon vertex.".to_string());
            }
            points.push([vertex[0], vertex[1]]);
        }
        check_outline(&points)?;
        Ok(points)
    }

    /// Split species sites into manual loose points and polygon allocations.
    pub fn split(
        areas: &[SpawnArea],
        kind: &str,
        points: &[Point],
        manual: i32,
        max: i32,
    ) -> Result<Vec<Pool>, String> {
        let mut result = Vec::new();
        let mut claimed = vec![false; points.len()];
        let mut total = manual;
        for area in areas
            .iter()
            .filter(|area| area.species.as_deref() == Some(kind))
        {
            let indices = area
                .indices
                .as_ref()
                .ok_or_else(|| "Each point belongs to at most one polygon.".to_string())?;
            let path = area.shape()?;
            let mut group = Vec::with_capacity(indices.len());
            for &index in indices {
                let Some(slot) = usize::try_from(index)
                    .ok()
                    .and_then(|index| claimed.get_mut(index))
                else {
                    return Err("Each point belongs to at most one polygon.".to_string());
                };
                if *slot {
                    return Err("Each point belongs to at most one polygon.".to_string());
                }
                let point = points[index as usize];
                if !polygon_contains(
                    &path,
                    f64::from(point.x) / 1000.0,
                    f64::from(point.y) / 1000.0,
                ) {
                    return Err(format!("{kind} point outside its polygon."));
                }
                *slot = true;
                group.push(point);
            }
            total += area.count;
            result.push(Pool {
                id: area.id,
                points: group,
                count: area.count,
            });
        }
        let claimed_count = claimed.iter().filter(|claimed| **claimed).count();
        if total > max || points.len() - claimed_count < manual as usize {
            return Err(format!("Check manual and polygon limits for {kind}."));
        }
        let loose: Vec<Point> = points
            .iter()
            .enumerate()
            .filter(|(index, _)| !claimed[*index])
            .map(|(_, point)| *point)
            .collect();
        result.insert(
            0,
            Pool {
                id: 0,
                points: loose,
                count: manual,
            },
        );
        Ok(result)
    }
}

/// Reject outlines with repeated corners, crossing edges or far-off corners.
pub(crate) fn check_outline(points: &[[f64; 2]]) -> Result<(), String> {
    if points
        .iter()
        .any(|[x, z]| !(x.abs() <= 500.0 && z.abs() <= 500.0))
    {
        return Err("Invalid polygon vertex.".to_string());
    }
    let n = points.len();
    for i in 0..n {
        let a = points[i];
        let b = points[(i + 1) % n];
        if a[0] == b[0] && a[1] == b[1] {
            return Err("Duplicate polygon vertex.".to_string());
        }
        for j in (i + 2)..n {
            if i == 0 && j == n - 1 {
                continue;
            }
            let c = points[j];
            let d = points[(j + 1) % n];
            if lines_intersect(a, b, c, d) {
                return Err("Polygon edges cannot cross.".to_string());
            }
        }
    }
    Ok(())
}

fn orientation(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

fn on_segment(a: [f64; 2], b: [f64; 2], p: [f64; 2]) -> bool {
    p[0] >= a[0].min(b[0])
        && p[0] <= a[0].max(b[0])
        && p[1] >= a[1].min(b[1])
        && p[1] <= a[1].max(b[1])
}

pub(crate) fn lines_intersect(a: [f64; 2], b: [f64; 2], c: [f64; 2], d: [f64; 2]) -> bool {
    let ab_c = orientation(a, b, c);
    let ab_d = orientation(a, b, d);
    let cd_a = orientation(c, d, a);
    let cd_b = orientation(c, d, b);
    if ab_c == 0.0 && on_segment(a, b, c) {
        return true;
    }
    if ab_d == 0.0 && on_segment(a, b, d) {
        return true;
    }
    if cd_a == 0.0 && on_segment(c, d, a) {
        return true;
    }
    if cd_b == 0.0 && on_segment(c, d, b) {
        return true;
    }
    (ab_c > 0.0) != (ab_d > 0.0) && (cd_a > 0.0) != (cd_b > 0.0)
}

pub(crate) fn polygon_contains(vertices: &[[f64; 2]], x: f64, y: f64) -> bool {
    let mut winding = 0;
    let n = vertices.len();
    for i in 0..n {
        let a = vertices[i];
        let b = vertices[(i + 1) % n];
        if a[1] <= y {
            if b[1] > y && orientation(a, b, [x, y]) > 0.0 {
                winding += 1;
            }
        } else if b[1] <= y && orientation(a, b, [x, y]) < 0.0 {
            winding -= 1;
        }
    }
    winding != 0
}

#[cfg(test)]
mod tests {
    use super::*;

    fn area(
        id: i32,
        kind: &str,
        vertices: &[[f64; 2]],
        indices: &[i32],
        count: i32,
    ) -> Option<SpawnArea> {
        Some(SpawnArea {
            id,
            species: Some(kind.to_string()),
            vertices: Some(vertices.iter().map(|v| Some(v.to_vec())).collect()),
            indices: Some(indices.to_vec()),
            count,
        })
    }

    fn kinds() -> HashSet<String> {
        ["wood", "ore"]
            .into_iter()
            .map(ToString::to_string)
            .collect()
    }

    #[test]
    fn validates_polygon_messages() {
        let square = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]];
        let same = [area(1, "wood", &square, &[0], 1)];
        assert!(SpawnArea::validate(Some(&same[..]), &kinds()).is_ok());

        let duplicate = [area(
            1,
            "wood",
            &[[0.0, 20.0], [0.0, 20.0], [1.0, 2.0]],
            &[0],
            1,
        )];
        assert_eq!(
            SpawnArea::validate(Some(&duplicate[..]), &kinds()).unwrap_err(),
            "Duplicate polygon vertex."
        );

        let crossing = [area(
            1,
            "wood",
            &[[0.0, 0.0], [10.0, 10.0], [0.0, 10.0], [10.0, 0.0]],
            &[0],
            1,
        )];
        assert_eq!(
            SpawnArea::validate(Some(&crossing[..]), &kinds()).unwrap_err(),
            "Polygon edges cannot cross."
        );

        let invalid_count = [area(1, "ore", &square, &[0], 2)];
        assert_eq!(
            SpawnArea::validate(Some(&invalid_count[..]), &kinds()).unwrap_err(),
            "Invalid polygon, species or active limit."
        );
    }

    #[test]
    fn splits_manual_and_polygon_points() {
        let square = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]];
        let areas =
            SpawnArea::validate(Some(&[area(2, "wood", &square, &[1, 3], 2)][..]), &kinds())
                .unwrap();
        let points = [
            Point::new(1_000, 1_000, 0),
            Point::new(2_000, 2_000, 0),
            Point::new(3_000, 3_000, 0),
            Point::new(4_000, 4_000, 0),
        ];
        let pools = SpawnArea::split(&areas, "wood", &points, 2, 128).unwrap();
        assert_eq!(pools[0].id, 0);
        assert_eq!(pools[0].points, vec![points[0], points[2]]);
        assert_eq!(pools[1].id, 2);
        assert_eq!(pools[1].points, vec![points[1], points[3]]);
        assert_eq!(
            SpawnArea::split(&areas, "wood", &points, 3, 128).unwrap_err(),
            "Check manual and polygon limits for wood."
        );
    }

    #[test]
    fn spacing_finds_neighbours_across_cells() {
        let mut spacing = Spacing::default();
        assert!(spacing.take(Point::new(-100, 1_900, 0)));
        assert!(!spacing.take(Point::new(100, 2_100, 0)));
        assert!(!spacing.take(Point::new(-2_100, 1_900, 0)));
        assert!(spacing.take(Point::new(-2_101, 1_900, 0)));
        assert!(spacing.take(Point::new(-100, 1_900, 2_001)));
    }

    #[test]
    fn rejects_points_outside_polygon() {
        let square = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]];
        let areas =
            SpawnArea::validate(Some(&[area(1, "ore", &square, &[0], 1)][..]), &kinds()).unwrap();
        let points = [Point::new(20_000, 20_000, 0)];
        assert_eq!(
            SpawnArea::split(&areas, "ore", &points, 1, 128).unwrap_err(),
            "ore point outside its polygon."
        );
    }
}
