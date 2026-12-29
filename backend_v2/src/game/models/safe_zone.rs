//! Safe zone polygons drawn in the dashboard map editor.
//!
//! Heroes inside a zone cannot fight anyone, and monsters cannot enter it.
//! One file per region, `world-edits/<region>-safe.json`, holds the zones.
//! The rings around teleports are safe as well, but follow the teleports.

use std::fs;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

use crate::game::models::nav::Point;
use crate::game::models::spawn_area::{check_outline, lines_intersect, polygon_contains};
use crate::game::models::teleport::in_ring;
use crate::game::models::world_edit::WorldEditError;
use crate::ids::uuid_v4;

const LIMIT: usize = 128;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SafeZone {
    pub id: i32,
    /// Corners in metres, X then Z.
    pub vertices: Vec<[f64; 2]>,
}

impl SafeZone {
    pub fn contains(&self, x: f64, z: f64) -> bool {
        polygon_contains(&self.vertices, x, z)
    }

    /// True when the two outlines touch, cross, or one lies inside the other.
    pub fn overlaps(&self, other: &[[f64; 2]]) -> bool {
        let edges = |path: &[[f64; 2]]| -> Vec<([f64; 2], [f64; 2])> {
            (0..path.len())
                .map(|index| (path[index], path[(index + 1) % path.len()]))
                .collect()
        };
        let theirs = edges(other);
        edges(&self.vertices)
            .iter()
            .any(|(a, b)| theirs.iter().any(|(c, d)| lines_intersect(*a, *b, *c, *d)))
            || other.first().is_some_and(|v| self.contains(v[0], v[1]))
            || self
                .vertices
                .first()
                .is_some_and(|v| polygon_contains(other, v[0], v[1]))
    }
}

#[derive(Debug, Clone, Default, Deserialize)]
pub struct SafeDraft {
    #[serde(default)]
    pub revision: Option<String>,
    #[serde(default)]
    pub areas: Vec<SafeZone>,
}

/// The saved zones of one region.
#[derive(Debug, Clone)]
pub struct SafeLayout {
    zones: Vec<SafeZone>,
    /// Box around each zone in metres: left, top, right, bottom.
    bounds: Vec<[f64; 4]>,
    /// Middles of the rings around teleports and arrival spots.
    rings: Vec<[f64; 2]>,
    revision: String,
    file: PathBuf,
    previous: Option<String>,
}

impl SafeLayout {
    pub fn load(directory: &Path, region: &str) -> anyhow::Result<Self> {
        let file = directory.join(format!("{region}-safe.json"));
        let mut layout = Self {
            zones: Vec::new(),
            bounds: Vec::new(),
            rings: Vec::new(),
            revision: uuid_v4(),
            previous: None,
            file,
        };
        if layout.file.exists() {
            let text = fs::read_to_string(&layout.file)?;
            let draft: SafeDraft = serde_json::from_str(&text)?;
            check(&draft.areas).map_err(|message| anyhow::anyhow!(message))?;
            layout.previous = Some(text);
            layout.install(draft.areas);
        }
        Ok(layout)
    }

    pub fn zones(&self) -> &[SafeZone] {
        &self.zones
    }

    pub fn rings(&self) -> &[[f64; 2]] {
        &self.rings
    }

    pub fn set_rings(&mut self, rings: Vec<[f64; 2]>) {
        self.rings = rings;
    }

    pub fn contains(&self, point: Point) -> bool {
        if in_ring(&self.rings, point) {
            return true;
        }
        let (x, z) = (f64::from(point.x) / 1000.0, f64::from(point.y) / 1000.0);
        self.zones.iter().zip(&self.bounds).any(|(zone, bounds)| {
            x >= bounds[0]
                && z >= bounds[1]
                && x <= bounds[2]
                && z <= bounds[3]
                && zone.contains(x, z)
        })
    }

    pub fn editor(&self) -> Value {
        json!({ "revision": self.revision, "sites": [], "areas": self.zones })
    }

    /// Check a draft without the monster rules, which need the population.
    pub fn validate(&self, draft: &SafeDraft) -> Result<(), WorldEditError> {
        if draft.revision.as_deref() != Some(self.revision.as_str()) {
            return Err(WorldEditError::invalid(
                "Safe zones changed. Reload before saving.",
            ));
        }
        check(&draft.areas).map_err(WorldEditError::invalid)
    }

    pub fn save(&mut self, draft: SafeDraft) -> Result<(), WorldEditError> {
        self.validate(&draft)?;
        let current = if self.file.exists() {
            Some(fs::read_to_string(&self.file)?)
        } else {
            None
        };
        if current != self.previous {
            return Err(WorldEditError::invalid(
                "Safe zones changed externally. Restart and reload.",
            ));
        }
        if let Some(parent) = self.file.parent() {
            fs::create_dir_all(parent)?;
        }
        let text = json!({ "areas": draft.areas }).to_string();
        let temp = self.file.with_extension(format!("{}.tmp", uuid_v4()));
        fs::write(&temp, &text)?;
        if let Err(error) = fs::rename(&temp, &self.file) {
            let _ = fs::remove_file(&temp);
            return Err(error.into());
        }
        self.previous = Some(text);
        self.revision = uuid_v4();
        self.install(draft.areas);
        Ok(())
    }

    fn install(&mut self, zones: Vec<SafeZone>) {
        self.bounds = zones
            .iter()
            .map(|zone| {
                zone.vertices.iter().fold(
                    [f64::MAX, f64::MAX, f64::MIN, f64::MIN],
                    |bounds, [x, z]| {
                        [
                            bounds[0].min(*x),
                            bounds[1].min(*z),
                            bounds[2].max(*x),
                            bounds[3].max(*z),
                        ]
                    },
                )
            })
            .collect();
        self.zones = zones;
    }
}

fn check(zones: &[SafeZone]) -> Result<(), String> {
    if zones.len() > LIMIT {
        return Err(format!("At most {LIMIT} safe zones per map."));
    }
    for (index, zone) in zones.iter().enumerate() {
        if zone.id < 1
            || zones[..index].iter().any(|other| other.id == zone.id)
            || !(3..=128).contains(&zone.vertices.len())
        {
            return Err("Invalid safe zone.".to_string());
        }
        check_outline(&zone.vertices)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn draft(layout: &SafeLayout, corners: &[[f64; 2]]) -> SafeDraft {
        SafeDraft {
            revision: Some(layout.revision.clone()),
            areas: vec![SafeZone {
                id: 1,
                vertices: corners.to_vec(),
            }],
        }
    }

    #[test]
    fn saves_reloads_and_rejects_bad_drafts() {
        let directory = tempfile::tempdir().unwrap();
        let mut layout = SafeLayout::load(directory.path(), "town").unwrap();
        let triangle = [[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]];
        let old = draft(&layout, &triangle);
        layout.save(old.clone()).unwrap();
        assert!(layout.contains(Point::new(2_000, 2_000, 0)));
        assert!(!layout.contains(Point::new(8_000, 8_000, 0)));
        assert!(layout.save(old).is_err(), "stale revision");
        let crossing = [[0.0, 0.0], [10.0, 10.0], [0.0, 10.0], [10.0, 0.0]];
        assert!(layout.save(draft(&layout, &crossing)).is_err());
        assert!(layout.save(draft(&layout, &triangle[..2])).is_err());

        let again = SafeLayout::load(directory.path(), "town").unwrap();
        assert!(again.contains(Point::new(2_000, 2_000, 0)));
        std::fs::write(directory.path().join("town-safe.json"), "{}").unwrap();
        assert!(
            layout.save(draft(&layout, &triangle)).is_err(),
            "edited by hand"
        );
    }
}
