//! Teleports placed and paired in the dashboard map editor.
//!
//! `data/road_portals.json` and the navigation maps bring the first layout.
//! `world-edits/teleports.json` replaces it once somebody saves in the editor.

use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

use crate::content::regions;
use crate::content::road_portals::Link;
use crate::game::models::nav::{Point, Portal};
use crate::game::models::world_edit::WorldEditError;
use crate::ids::uuid_v4;

const LIMIT: usize = 200;
/// Travel works within 2.45 m of a gate, so closer gates would be ambiguous.
const SPACING: f64 = 5.0;
const ARRIVAL_REACH: f64 = 8.0;
/// Every gate brings a safe ring of this radius in metres, and so does the
/// spot where players arrive. Nobody can remove it in the editor.
pub const SAFE_RADIUS: f64 = 3.0;
/// Travel gates that are part of the scenery.
const FIXED: [&str; 2] = ["town", "dragon_lair"];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Gate {
    pub id: String,
    pub region: String,
    /// The gate with the menu of maps. It has no partner of its own.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub hub: bool,
    /// Metres: X, height, Z.
    pub position: [f64; 3],
    /// Where players arrive.
    pub approach: [f64; 3],
}

impl Gate {
    fn new(id: String, region: &str, hub: bool, position: Point, approach: Point) -> Self {
        Self {
            id,
            region: region.to_string(),
            hub,
            position: metres(position),
            approach: metres(approach),
        }
    }

    pub fn site(&self) -> Point {
        point(self.position)
    }

    pub fn arrival(&self) -> Point {
        point(self.approach)
    }

    fn fixed(&self) -> bool {
        self.hub && FIXED.contains(&self.region.as_str())
    }
}

#[derive(Debug, Clone, Default, Deserialize)]
pub struct TeleportDraft {
    #[serde(default)]
    pub revision: Option<String>,
    pub gates: Vec<Gate>,
    pub links: Vec<[String; 2]>,
}

#[derive(Serialize, Deserialize)]
struct Saved {
    gates: Vec<Gate>,
    links: Vec<[String; 2]>,
    /// The gates the game brought when this was saved. A gate nobody moved
    /// follows the game, and gates added by later updates still appear.
    shipped: Vec<Gate>,
}

#[derive(Debug, Clone)]
pub struct Teleports {
    gates: Vec<Gate>,
    links: Vec<[String; 2]>,
    shipped: Vec<Gate>,
    revision: String,
    /// Grows with every save, so sessions know when to send the layout again.
    version: u64,
    file: Option<PathBuf>,
    previous: Option<String>,
}

fn metres(point: Point) -> [f64; 3] {
    [point.x, point.height, point.y].map(|value| f64::from(value) / 1000.0)
}

pub fn point(metres: [f64; 3]) -> Point {
    let [x, height, z] = metres.map(|value| (value * 1000.0).round() as i32);
    Point::new(x, z, height)
}

fn gap(a: [f64; 3], b: [f64; 3]) -> f64 {
    (a[0] - b[0]).hypot(a[2] - b[2])
}

/// Whether a point is in the safe ring around one of these spots.
pub fn in_ring(spots: &[[f64; 2]], point: Point) -> bool {
    let (x, z) = (f64::from(point.x) / 1000.0, f64::from(point.y) / 1000.0);
    spots
        .iter()
        .any(|spot| (spot[0] - x).hypot(spot[1] - z) <= SAFE_RADIUS)
}

impl Teleports {
    pub fn new(hubs: &HashMap<String, Portal>, roads: Vec<Link>) -> Self {
        let mut gates: Vec<Gate> = regions::ALL
            .iter()
            .filter_map(|region| {
                let hub = hubs.get(*region)?;
                let id = format!("travel_{region}");
                Some(Gate::new(id, region, true, hub.position, hub.approach))
            })
            .collect();
        let mut links = Vec::new();
        for link in roads {
            links.push([link.a.id.clone(), link.b.id.clone()]);
            for end in [link.a, link.b] {
                gates.push(Gate::new(
                    end.id,
                    &end.region,
                    false,
                    end.position,
                    end.approach,
                ));
            }
        }
        Self {
            shipped: gates.clone(),
            gates,
            links,
            revision: uuid_v4(),
            version: 1,
            file: None,
            previous: None,
        }
    }

    pub fn load(&mut self, directory: &Path) -> anyhow::Result<()> {
        let file = directory.join("teleports.json");
        if file.exists() {
            let text = fs::read_to_string(&file)?;
            let saved: Saved = serde_json::from_str(&text)?;
            check(&saved.gates, &saved.links).map_err(|message| anyhow::anyhow!(message))?;
            self.merge(saved);
            self.previous = Some(text);
        }
        self.file = Some(file);
        Ok(())
    }

    fn merge(&mut self, saved: Saved) {
        let find = |list: &[Gate], id: &str| list.iter().find(|gate| gate.id == id).cloned();
        let mut gates = Vec::new();
        for gate in saved.gates {
            let current = find(&self.shipped, &gate.id);
            let untouched = find(&saved.shipped, &gate.id).as_ref() == Some(&gate);
            match current {
                Some(current) if untouched || gate.fixed() => gates.push(current),
                None if untouched || gate.hub => {}
                _ => gates.push(gate),
            }
        }
        for gate in &self.shipped {
            if find(&saved.shipped, &gate.id).is_none() && find(&gates, &gate.id).is_none() {
                gates.push(gate.clone());
            }
        }
        let exists = |id: &String| gates.iter().any(|gate| gate.id == *id);
        let mut links: Vec<[String; 2]> = saved.links;
        links.retain(|link| link.iter().all(exists));
        for link in &self.links {
            let added = link.iter().any(|id| find(&saved.shipped, id).is_none());
            let free = |id: &String| links.iter().all(|other| !other.contains(id));
            if added && link.iter().all(|id| exists(id) && free(id)) {
                links.push(link.clone());
            }
        }
        self.gates = gates;
        self.links = links;
    }

    pub fn version(&self) -> u64 {
        self.version
    }

    pub fn hub(&self, region: &str) -> Option<&Gate> {
        self.gates
            .iter()
            .find(|gate| gate.hub && gate.region == region)
    }

    fn gate(&self, id: &str) -> Option<&Gate> {
        self.gates.iter().find(|gate| gate.id == id)
    }

    /// Both directions of every pair: the gate and where it leads.
    pub fn routes(&self) -> impl Iterator<Item = (&Gate, &Gate)> {
        self.links
            .iter()
            .flat_map(|[a, b]| match (self.gate(a), self.gate(b)) {
                (Some(a), Some(b)) => vec![(a, b), (b, a)],
                _ => Vec::new(),
            })
    }

    /// The middles of the safe rings on a map, X then Z.
    pub fn ring_spots(&self, region: &str) -> Vec<[f64; 2]> {
        self.gates
            .iter()
            .filter(|gate| gate.region == region)
            .flat_map(|gate| [gate.position, gate.approach])
            .map(|[x, _, z]| [x, z])
            .collect()
    }

    pub fn hubs(&self) -> impl Iterator<Item = &Gate> {
        self.gates.iter().filter(|gate| gate.hub)
    }

    pub fn editor(&self) -> Value {
        let fixed: Vec<&str> = self
            .gates
            .iter()
            .filter(|gate| gate.fixed())
            .map(|gate| gate.id.as_str())
            .collect();
        json!({
            "revision": self.revision,
            "gates": self.gates,
            "links": self.links,
            "fixed": fixed,
            "safeRadius": SAFE_RADIUS,
        })
    }

    /// `ground` lists the reachable cells near a point of a map.
    pub fn save(
        &mut self,
        draft: TeleportDraft,
        reachable: impl Fn(&str, Point) -> bool,
    ) -> Result<(), WorldEditError> {
        let invalid = |message: &str| Err(WorldEditError::invalid(message));
        if draft.revision.as_deref() != Some(self.revision.as_str()) {
            return invalid("Teleports changed. Reload before saving.");
        }
        check(&draft.gates, &draft.links).map_err(WorldEditError::invalid)?;
        let hubs = |gates: &[Gate]| -> HashSet<(String, String)> {
            gates
                .iter()
                .filter(|gate| gate.hub)
                .map(|gate| (gate.id.clone(), gate.region.clone()))
                .collect()
        };
        if hubs(&draft.gates) != hubs(&self.gates) {
            return invalid("Travel gates can be moved, but not added or deleted.");
        }
        for (index, gate) in draft.gates.iter().enumerate() {
            if self.gate(&gate.id) == Some(gate) {
                continue;
            }
            if gate.fixed() {
                return invalid("This travel gate is part of the scenery and cannot move.");
            }
            if gap(gate.position, gate.approach) > ARRIVAL_REACH {
                return invalid("Keep the arrival spot within 8 m of its teleport.");
            }
            if !reachable(&gate.region, gate.site()) || !reachable(&gate.region, gate.arrival()) {
                return invalid("Place teleports and arrival spots on walkable ground.");
            }
            let crowded = draft.gates.iter().enumerate().any(|(other, near)| {
                other != index
                    && near.region == gate.region
                    && gap(near.position, gate.position) < SPACING
            });
            if crowded {
                return invalid("Keep teleports at least 5 m apart.");
            }
        }
        let Some(file) = &self.file else {
            return invalid("Teleports cannot be saved here.");
        };
        let current = if file.exists() {
            Some(fs::read_to_string(file)?)
        } else {
            None
        };
        if current != self.previous {
            return invalid("Teleports changed externally. Restart and reload.");
        }
        if let Some(parent) = file.parent() {
            fs::create_dir_all(parent)?;
        }
        let saved = Saved {
            gates: draft.gates,
            links: draft.links,
            shipped: self.shipped.clone(),
        };
        let text = json!(saved).to_string();
        let temp = file.with_extension(format!("{}.tmp", uuid_v4()));
        fs::write(&temp, &text)?;
        if let Err(error) = fs::rename(&temp, file) {
            let _ = fs::remove_file(&temp);
            return Err(error.into());
        }
        self.previous = Some(text);
        self.revision = uuid_v4();
        self.version += 1;
        self.gates = saved.gates;
        self.links = saved.links;
        Ok(())
    }
}

/// The rules every layout meets, also one edited by hand.
fn check(gates: &[Gate], links: &[[String; 2]]) -> Result<(), String> {
    if gates.len() > LIMIT {
        return Err(format!("At most {LIMIT} teleports."));
    }
    let mut known: HashMap<&str, &Gate> = HashMap::new();
    for gate in gates {
        let named = (1..=60).contains(&gate.id.len())
            && gate
                .id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_');
        let placed = gate
            .position
            .iter()
            .chain(&gate.approach)
            .all(|value| value.is_finite() && value.abs() <= 2000.0);
        if !named
            || !placed
            || regions::code(&gate.region) == 0
            || known.insert(&gate.id, gate).is_some()
        {
            return Err("Invalid teleport.".to_string());
        }
    }
    let mut used = HashSet::new();
    for [a, b] in links {
        let (Some(from), Some(to)) = (known.get(a.as_str()), known.get(b.as_str())) else {
            return Err("A teleport leads to one that no longer exists.".to_string());
        };
        if from.hub || to.hub {
            return Err("Travel gates cannot be connected to a teleport.".to_string());
        }
        if from.region == to.region {
            return Err("A teleport must lead to another map.".to_string());
        }
        if !used.insert(a) || !used.insert(b) {
            return Err("A teleport can lead to one place only.".to_string());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn portal(x: i32) -> Portal {
        Portal {
            position: Point::new(x, 0, 0),
            approach: Point::new(x, 2_000, 0),
        }
    }

    fn shipped() -> Teleports {
        let hubs = [("town", 0), ("pines", 0)]
            .map(|(region, x)| (region.to_string(), portal(x)))
            .into();
        let mut roads = crate::content::road_portals::load().unwrap();
        roads.retain(|link| ["town-pines", "island-pines"].contains(&link.id.as_str()));
        Teleports::new(&hubs, roads)
    }

    fn loaded(directory: &Path) -> Teleports {
        let mut teleports = shipped();
        teleports.load(directory).unwrap();
        teleports
    }

    fn draft(teleports: &Teleports) -> TeleportDraft {
        serde_json::from_value(teleports.editor()).unwrap()
    }

    fn at<'a>(draft: &'a mut TeleportDraft, id: &str) -> &'a mut Gate {
        draft.gates.iter_mut().find(|gate| gate.id == id).unwrap()
    }

    #[test]
    fn a_saved_layout_survives_a_restart() {
        let directory = tempfile::tempdir().unwrap();
        let mut teleports = loaded(directory.path());
        let mut change = draft(&teleports);
        at(&mut change, "pines_S").position = [30.0, 0.0, 30.0];
        at(&mut change, "pines_S").approach = [30.0, 0.0, 33.0];
        change.links = vec![["town_N".to_string(), "island_S".to_string()]];
        teleports.save(change.clone(), |_, _| true).unwrap();
        assert_eq!(teleports.version(), 2);
        assert!(teleports.save(change, |_, _| true).is_err(), "stale");

        let again = loaded(directory.path());
        assert_eq!(again.gate("pines_S").unwrap().position, [30.0, 0.0, 30.0]);
        let routes: Vec<_> = again
            .routes()
            .map(|(from, to)| (from.id.as_str(), to.region.as_str()))
            .collect();
        assert_eq!(routes, [("town_N", "island"), ("island_S", "town")]);
    }

    #[test]
    fn updates_bring_new_gates_and_move_only_untouched_ones() {
        let directory = tempfile::tempdir().unwrap();
        let mut teleports = loaded(directory.path());
        let mut change = draft(&teleports);
        at(&mut change, "pines_S").position[0] += 9.0;
        at(&mut change, "pines_S").approach[0] += 9.0;
        change.gates.retain(|gate| gate.id != "island_S");
        change
            .links
            .retain(|link| !link.contains(&"island_S".to_string()));
        teleports.save(change, |_, _| true).unwrap();

        let mut roads = crate::content::road_portals::load().unwrap();
        roads.retain(|link| {
            ["town-pines", "island-pines", "ruins2-pines"].contains(&link.id.as_str())
        });
        for link in &mut roads {
            for end in [&mut link.a, &mut link.b] {
                end.position.x += 1_000;
            }
        }
        let mut updated = Teleports::new(&HashMap::new(), roads);
        let old = shipped();
        updated.load(directory.path()).unwrap();
        let x = |teleports: &Teleports, id: &str| teleports.gate(id).unwrap().site().x;
        assert_eq!(x(&updated, "town_N"), x(&old, "town_N") + 1_000);
        assert_eq!(x(&updated, "pines_S"), x(&old, "pines_S") + 9_000);
        assert!(updated.gate("island_S").is_none(), "deleted stays deleted");
        assert!(updated.gate("travel_town").is_none());
        let fresh = ["ruins2_W".to_string(), "pines_E".to_string()];
        assert!(updated.links.contains(&fresh));
        assert_eq!(updated.links.len(), 2);
    }

    #[test]
    fn bad_layouts_are_refused() {
        let directory = tempfile::tempdir().unwrap();
        let mut teleports = loaded(directory.path());
        let mut refused = |change: &dyn Fn(&mut TeleportDraft), ground: bool| {
            let mut bad = draft(&teleports);
            change(&mut bad);
            match teleports.save(bad, |_, _| ground) {
                Err(WorldEditError::Invalid(message)) => message,
                other => panic!("expected a refusal, got {other:?}"),
            }
        };
        let pair = |a: &str, b: &str| [a.to_string(), b.to_string()];
        let shift = |draft: &mut TeleportDraft| {
            at(draft, "town_N").position[0] += 1.0;
        };
        assert!(refused(&shift, false).contains("walkable"));
        let far = |draft: &mut TeleportDraft| at(draft, "town_N").position[0] += 20.0;
        assert!(refused(&far, true).contains("8 m"));
        let crowd = |draft: &mut TeleportDraft| {
            let next = at(draft, "pines_N").clone();
            let gate = at(draft, "pines_S");
            gate.position = next.position;
            gate.approach = next.approach;
        };
        assert!(refused(&crowd, true).contains("5 m apart"));
        let scenery = |draft: &mut TeleportDraft| at(draft, "travel_town").position[0] += 1.0;
        assert!(refused(&scenery, true).contains("scenery"));
        let lost = |draft: &mut TeleportDraft| draft.gates.retain(|gate| !gate.hub);
        assert!(refused(&lost, true).contains("Travel gates"));
        let same = |draft: &mut TeleportDraft| draft.links = vec![pair("pines_N", "pines_S")];
        assert!(refused(&same, true).contains("another map"));
        let twice = |draft: &mut TeleportDraft| {
            draft.links = vec![pair("town_N", "pines_S"), pair("town_N", "island_S")];
        };
        assert!(refused(&twice, true).contains("one place"));
        let ghost = |draft: &mut TeleportDraft| draft.links = vec![pair("town_N", "nowhere")];
        assert!(refused(&ghost, true).contains("no longer exists"));
    }
}
