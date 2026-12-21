//! Spawn slots for the static monster groups.
//!
//! The population service keeps the home point, leash, and respawn timer for
//! each slot. It never creates combat actors itself. A population due event
//! asks for ready spawns and the event loop turns them into spawn events.

use std::collections::BTreeMap;

use crate::content::monsters::MonsterCatalog;
use crate::content::regions;
use crate::game::models::nav::{NavigationMap, Point};
use crate::game::models::position::WorldPosition;
use crate::game::services::world::World;

/// Delay between a monster death and its replacement.
pub const RESPAWN_TICK_SCALE: u64 = 100;

#[derive(Debug, Clone)]
pub struct MonsterSpawnSpec {
    pub id: i64,
    pub species: String,
    pub region: String,
    pub point: Point,
    pub aggro: f64,
    pub leash: f64,
    pub wander: f64,
}

#[derive(Debug, Clone)]
struct Slot {
    id: Option<i64>,
    species: String,
    region: String,
    home: Point,
    sites: Vec<Point>,
    aggro: f64,
    leash: f64,
    wander: f64,
    respawn_ticks: u64,
    alive: bool,
    dormant: bool,
    due: u64,
}

struct RegionPopulation {
    slots: Vec<Slot>,
    next_id: i64,
    awakened: bool,
}

/// Spawn state keyed by region name.
pub struct MonsterPopulation {
    regions: BTreeMap<String, RegionPopulation>,
}

impl MonsterPopulation {
    pub fn new(world: &World, catalog: &MonsterCatalog) -> Self {
        let mut result = BTreeMap::new();
        for region in regions::ALL {
            let Some(map) = world.map(region) else {
                continue;
            };
            let Some(groups) = catalog.groups_for(region) else {
                continue;
            };
            let mut slots = Vec::new();
            for group in groups {
                if group.count <= 0 {
                    continue;
                }
                let homes = group_homes(map, catalog, group);
                let count = usize::try_from(group.count).unwrap_or(0).min(homes.len());
                if count == 0 {
                    eprintln!(
                        "[population] no spawn sites for {} in {}",
                        group.species, region
                    );
                    continue;
                }
                let dormant =
                    region == "dragon_lair" && group.species.starts_with("black_dragon_brood_");
                let sites = homes.clone();
                for home in homes.into_iter().take(count) {
                    slots.push(Slot {
                        id: None,
                        species: group.species.clone(),
                        region: region.to_string(),
                        home,
                        sites: sites.clone(),
                        aggro: group.aggro,
                        leash: group.leash,
                        wander: group.wander,
                        respawn_ticks: u64::try_from(group.respawn_seconds)
                            .unwrap_or(0)
                            .saturating_mul(RESPAWN_TICK_SCALE),
                        alive: false,
                        dormant,
                        due: if dormant { u64::MAX } else { 0 },
                    });
                }
            }
            if slots.is_empty() {
                continue;
            }
            let next_id = i64::from(regions::code(region)) * 1_000_000;
            result.insert(
                region.to_string(),
                RegionPopulation {
                    slots,
                    next_id,
                    awakened: false,
                },
            );
        }
        Self { regions: result }
    }

    /// Regions with at least one spawn slot.
    pub fn regions(&self) -> Vec<String> {
        self.regions.keys().cloned().collect()
    }

    /// Whether the dragon lair has been pulled awake.
    pub fn awakened(&self, region: &str) -> bool {
        self.regions
            .get(region)
            .is_some_and(|population| population.awakened)
    }

    pub fn set_awakened(&mut self, region: &str, awake: bool) {
        if let Some(population) = self.regions.get_mut(region) {
            population.awakened = awake;
        }
    }

    /// Slots that are dead and due at the given tick.
    pub fn due(&mut self, region: &str, tick: u64) -> Vec<MonsterSpawnSpec> {
        let Some(population) = self.regions.get_mut(region) else {
            return Vec::new();
        };
        let RegionPopulation {
            slots,
            next_id,
            awakened: _,
        } = population;
        let mut occupied: Vec<Point> = slots
            .iter()
            .filter(|slot| slot.alive)
            .map(|slot| slot.home)
            .collect();
        let mut spawns = Vec::new();
        for slot in slots.iter_mut() {
            if slot.alive || slot.dormant || slot.due > tick {
                continue;
            }
            let mut free: Vec<Point> = slot
                .sites
                .iter()
                .copied()
                .filter(|site| {
                    !occupied.iter().any(|home| {
                        *home == *site
                            || crate::game::combat::core::geometry::distance(*home, *site) <= 1.0
                    })
                })
                .collect();
            if free.is_empty() {
                slot.due = tick.saturating_add(100);
                continue;
            }
            if free.len() > 1 {
                free.retain(|site| *site != slot.home);
            }
            *next_id += 1;
            let index = (tick
                .wrapping_mul(6_364_136_223_846_793_005)
                .wrapping_add(next_id.unsigned_abs()))
                % free.len() as u64;
            slot.home = free[index as usize];
            occupied.push(slot.home);
            slot.id = Some(*next_id);
            slot.alive = true;
            slot.due = 0;
            spawns.push(MonsterSpawnSpec {
                id: *next_id,
                species: slot.species.clone(),
                region: slot.region.clone(),
                point: slot.home,
                aggro: slot.aggro,
                leash: slot.leash,
                wander: slot.wander,
            });
        }
        spawns
    }

    /// Record a monster death. Returns the region and the next spawn tick.
    ///
    /// The lair brood does not respawn on its own. The dragon summons it
    /// again after the shared brood clock allows another call.
    pub fn died(&mut self, id: i64, tick: u64) -> Option<(String, u64)> {
        for (region, population) in self.regions.iter_mut() {
            for slot in population.slots.iter_mut() {
                if slot.id == Some(id) && slot.alive {
                    slot.id = None;
                    slot.alive = false;
                    if slot.species.starts_with("black_dragon_brood_") {
                        slot.dormant = true;
                        slot.due = u64::MAX;
                    } else {
                        slot.due = tick.saturating_add(slot.respawn_ticks);
                    }
                    return Some((region.clone(), slot.due));
                }
            }
        }
        None
    }

    /// Put every dormant lair brood slot back on the map.
    pub fn summon_brood(&mut self, tick: u64) -> Vec<MonsterSpawnSpec> {
        let Some(population) = self.regions.get_mut("dragon_lair") else {
            return Vec::new();
        };
        for slot in &mut population.slots {
            if slot.species.starts_with("black_dragon_brood_") && slot.dormant {
                slot.dormant = false;
                slot.due = tick;
            }
        }
        self.due("dragon_lair", tick)
    }

    /// Remove every living lair brood actor. Returns the actor ids to remove
    /// from the combat world.
    pub fn dismiss_brood(&mut self) -> Vec<i64> {
        let Some(population) = self.regions.get_mut("dragon_lair") else {
            return Vec::new();
        };
        let mut ids = Vec::new();
        for slot in &mut population.slots {
            if !slot.species.starts_with("black_dragon_brood_") {
                continue;
            }
            if let Some(id) = slot.id.take() {
                ids.push(id);
            }
            slot.alive = false;
            slot.dormant = true;
            slot.due = u64::MAX;
        }
        ids
    }

    /// The earliest pending respawn in a region.
    pub fn next_due(&self, region: &str) -> Option<u64> {
        self.regions.get(region).and_then(|population| {
            population
                .slots
                .iter()
                .filter(|slot| !slot.alive && !slot.dormant)
                .map(|slot| slot.due)
                .min()
        })
    }

    pub fn slots_for(&self, region: &str) -> usize {
        self.regions
            .get(region)
            .map_or(0, |population| population.slots.len())
    }

    pub fn alive_for(&self, region: &str) -> usize {
        self.regions.get(region).map_or(0, |population| {
            population.slots.iter().filter(|slot| slot.alive).count()
        })
    }

    pub fn has_region(&self, region: &str) -> bool {
        self.regions.contains_key(region)
    }

    /// Spawned slots in slot order, matching Java's population snapshot.
    pub fn spawned(&self, region: &str) -> Vec<(i64, String)> {
        self.regions
            .get(region)
            .map_or_else(Vec::new, |population| {
                population
                    .slots
                    .iter()
                    .filter_map(|slot| {
                        (slot.alive && slot.id.is_some())
                            .then(|| (slot.id.unwrap(), slot.species.clone()))
                    })
                    .collect()
            })
    }
}

fn group_homes(
    map: &NavigationMap,
    catalog: &MonsterCatalog,
    group: &crate::content::monsters::MonsterGroup,
) -> Vec<Point> {
    if let Some(center) = group.center {
        let point = Point::new(
            (center[0] * 1000.0).round() as i32,
            (center[2] * 1000.0).round() as i32,
            (center[1] * 1000.0).round() as i32,
        );
        return resolve(map, point)
            .into_iter()
            .map(|cell| map.point(cell))
            .collect();
    }
    let Some(sites) = catalog.sites_for(&group.species) else {
        return Vec::new();
    };
    sites
        .iter()
        .filter_map(|site| {
            let point = Point::new(
                (site[0] * 1000.0).round() as i32,
                (site[1] * 1000.0).round() as i32,
                0,
            );
            resolve(map, point)
        })
        .map(|cell| map.point(cell))
        .collect()
}

fn resolve(map: &NavigationMap, point: Point) -> Option<i32> {
    let cell = map.unique_surface(WorldPosition::new(point.x, point.y));
    if cell >= 0 {
        return Some(cell);
    }
    let cell = map.nearest(point, 750, 500);
    (cell >= 0).then_some(cell)
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
    use crate::content::monsters::MonsterCatalog;

    fn catalog(root: &Path) -> MonsterCatalog {
        MonsterCatalog::load(root.join("data"), root.join("server")).unwrap()
    }

    #[test]
    fn lair_brood_waits_for_the_dragon_and_does_not_respawn() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("server/maps"), &["dragon_lair"]).unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::new(&world, &monsters);
        assert_eq!(population.slots_for("dragon_lair"), 4);
        assert_eq!(population.due("dragon_lair", 0).len(), 1);
        assert_eq!(population.alive_for("dragon_lair"), 1);

        let brood = population.summon_brood(0);
        assert_eq!(brood.len(), 3);
        assert!(
            brood
                .iter()
                .all(|spawn| spawn.species.starts_with("black_dragon_brood_"))
        );
        assert_eq!(population.alive_for("dragon_lair"), 4);

        let dismissed = population.dismiss_brood();
        assert_eq!(dismissed.len(), 3);
        assert_eq!(population.alive_for("dragon_lair"), 1);

        let again = population.summon_brood(10);
        assert_eq!(again.len(), 3);
        let due = population.died(again[0].id, 20).unwrap();
        assert_eq!(due.1, u64::MAX);
        assert_eq!(population.alive_for("dragon_lair"), 3);
    }

    #[test]
    fn wetlands_spawns_its_active_groups() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("server/maps"), &["wetlands"]).unwrap();
        let monsters = catalog(&root);
        let mut population = MonsterPopulation::new(&world, &monsters);
        assert_eq!(population.slots_for("wetlands"), 61);

        let spawns = population.due("wetlands", 0);
        assert_eq!(spawns.len(), 61);
        assert!(spawns.iter().any(|spawn| spawn.species == "ossivar"));
        let ossivar = spawns
            .iter()
            .find(|spawn| spawn.species == "ossivar")
            .unwrap();
        assert_eq!(ossivar.leash, 22.0);
        assert!(population.alive_for("wetlands") == 61);

        let due = population.died(ossivar.id, 10).unwrap();
        assert_eq!(due.0, "wetlands");
        assert_eq!(due.1, 10 + 90 * RESPAWN_TICK_SCALE);
        assert!(population.due("wetlands", 10).is_empty());
        let respawn = population.due("wetlands", due.1);
        assert_eq!(respawn.len(), 1);
        assert_eq!(respawn[0].species, "ossivar");
        assert_ne!(respawn[0].id, ossivar.id);
    }
}
