//! 3D range and line helpers.

use crate::game::models::nav::Point;

/// Distance in gameplay units. Points are stored in thousandths.
pub fn distance(a: Point, b: Point) -> f64 {
    let height = a.height as i64 - b.height as i64;
    let horizontal = a.horizontal().distance_squared(b.horizontal());
    (((horizontal + height * height) as f64).sqrt()) / 1000.0
}

/// True when the horizontal and vertical distance to the target edge fits in
/// the range. The target radius is added to the reach.
pub fn in_range(origin: Point, target: Point, radius: f64, range: f64) -> bool {
    distance(origin, target) <= range + radius
}

/// True when the target is alive and the range check passes.
pub fn in_range_of(origin: Option<Point>, target: Option<Point>, radius: f64, range: f64) -> bool {
    match (origin, target) {
        (Some(origin), Some(target)) => in_range(origin, target, radius, range),
        _ => false,
    }
}

/// Horizontal distance only. Use this for gap scaling where height should not
/// change the result.
pub fn horizontal_distance(a: Point, b: Point) -> f64 {
    (a.horizontal().distance_squared(b.horizontal()).max(0) as f64).sqrt() / 1000.0
}

/// Integer tile distance. Java's `Position.distanceTo` measures whole tiles and
/// ignores height and sub-tile offsets.
pub fn tile_distance(a: Point, b: Point) -> f64 {
    a.horizontal()
        .tile_position()
        .distance_to(b.horizontal().tile_position())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn range_adds_target_radius() {
        let origin = Point::new(0, 0, 0);
        let target = Point::new(2000, 0, 0);
        assert!(in_range(origin, target, 0.4, 2.3));
        assert!(!in_range(origin, target, 0.4, 1.5));
    }

    #[test]
    fn tile_distance_uses_whole_tiles() {
        let a = Point::new(100, 100, 0);
        let b = Point::new(900, 900, 5000);
        assert_eq!(tile_distance(a, b), 0.0);
        let far = Point::new(2100, 100, 5000);
        assert_eq!(tile_distance(a, far), 2.0);
    }

    #[test]
    fn distance_uses_height() {
        let a = Point::new(0, 0, 0);
        let b = Point::new(3000, 4000, 0);
        assert_eq!(distance(a, b), 5.0);
        let high = Point::new(3000, 4000, 12000);
        let expected = ((3000i64 * 3000 + 4000 * 4000 + 12000 * 12000) as f64).sqrt() / 1000.0;
        assert!((distance(a, high) - expected).abs() < 1e-9);
    }
}
