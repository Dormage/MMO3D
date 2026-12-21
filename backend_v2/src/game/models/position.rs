//! World and tile coordinates. Values are thousandths of a gameplay unit.

use serde::{Deserialize, Serialize};

/// Java `WorldCoord.TILE_SCALE`.
pub const TILE_SCALE: i32 = 1000;

pub fn range_milli_tiles(tile_range: i32) -> i32 {
    tile_range.max(0) * TILE_SCALE + TILE_SCALE / 2
}

pub fn search_radius_tiles(range_milli_tiles: i32) -> i32 {
    1.max((range_milli_tiles + TILE_SCALE - 1) / TILE_SCALE)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub struct WorldPosition {
    pub x: i32,
    pub y: i32,
}

impl WorldPosition {
    pub fn new(x: i32, y: i32) -> Self {
        Self { x, y }
    }

    pub fn distance_squared(self, other: WorldPosition) -> i64 {
        let dx = self.x as i64 - other.x as i64;
        let dy = self.y as i64 - other.y as i64;
        dx * dx + dy * dy
    }

    pub fn chebyshev_distance(self, other: WorldPosition) -> i32 {
        (self.x - other.x).abs().max((self.y - other.y).abs())
    }

    pub fn tile_position(self) -> Position {
        Position {
            x: self.x.div_euclid(TILE_SCALE),
            y: self.y.div_euclid(TILE_SCALE),
        }
    }

    pub fn center_of_tile(tile: Position) -> Self {
        Self {
            x: tile.x * TILE_SCALE + TILE_SCALE / 2,
            y: tile.y * TILE_SCALE + TILE_SCALE / 2,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct Position {
    pub x: i32,
    pub y: i32,
}

impl Position {
    pub fn new(x: i32, y: i32) -> Self {
        Self { x, y }
    }

    pub fn distance_to(self, other: Position) -> f64 {
        let dx = self.x as f64 - other.x as f64;
        let dy = self.y as f64 - other.y as f64;
        (dx * dx + dy * dy).sqrt()
    }
}

/// Java `Math.round` for a finite double: floor(x + 0.5), including negatives.
pub fn java_round(value: f64) -> i64 {
    (value + 0.5).floor() as i64
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tile_scale_matches_the_java_helpers() {
        assert_eq!(range_milli_tiles(3), 3500);
        assert_eq!(range_milli_tiles(-2), 500);
        assert_eq!(search_radius_tiles(3500), 4);
        assert_eq!(search_radius_tiles(1), 1);
        assert_eq!(
            WorldPosition::new(-1, -1).tile_position(),
            Position::new(-1, -1)
        );
        assert_eq!(
            WorldPosition::center_of_tile(Position::new(2, 3)),
            WorldPosition::new(2500, 3500)
        );
        assert_eq!(java_round(-1.5), -1);
        assert_eq!(java_round(2.5), 3);
    }
}
