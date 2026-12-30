//! Counts what the world gives out: wood, ore and essence. The Farmed
//! resources page of the dashboard shows the totals.

use std::collections::HashMap;

use serde_json::{Map, Value, json};

use crate::content::regions;
use crate::sim::state::Sim;

/// The resources with the station that refines them.
pub const RESOURCES: [(&str, &str); 3] = [
    ("wood", "mill_wood"),
    ("ore", "smelt_ore"),
    ("essence", "refine_essence"),
];
pub const ESSENCE: &str = "essence";
/// Totals are saved per five minutes.
pub const BUCKET_MS: i64 = 300_000;
const FLUSH_TICKS: u64 = 1_000;

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Flow {
    /// Trees, rocks and creatures that came back.
    pub spawned: i64,
    /// Trees and rocks used up, creatures looted.
    pub finished: i64,
    /// Logs, ore and essence that dropped.
    pub farmed: i64,
}

#[derive(Debug, Default)]
pub struct ResourceFlow {
    pending: HashMap<(&'static str, String), Flow>,
}

impl ResourceFlow {
    fn entry(&mut self, resource: &str, region: &str) -> Option<&mut Flow> {
        let (key, _) = RESOURCES.iter().find(|(key, _)| *key == resource)?;
        // Every arena run has a map name of its own.
        let region = if regions::ALL.contains(&region) {
            region
        } else {
            "arena"
        };
        Some(self.pending.entry((key, region.to_string())).or_default())
    }

    pub fn farmed(&mut self, resource: &str, region: &str, amount: i32) {
        if let Some(flow) = self.entry(resource, region) {
            flow.finished += 1;
            flow.farmed += i64::from(amount);
        }
    }

    pub fn spawned(&mut self, resource: &str, region: &str, amount: i64) {
        if amount > 0
            && let Some(flow) = self.entry(resource, region)
        {
            flow.spawned += amount;
        }
    }
}

pub(crate) fn tick(sim: &mut Sim) {
    if sim.tick.is_multiple_of(FLUSH_TICKS) {
        flush(sim);
    }
}

/// Save what was counted since the last time. A failed save is tried again.
pub(crate) fn flush(sim: &mut Sim) {
    for (region, kind) in sim.gathering.take_respawned() {
        sim.resource_flow.spawned(&kind, &region, 1);
    }
    for (region, amount) in sim.monsters.take_respawned() {
        sim.resource_flow.spawned(ESSENCE, &region, amount);
    }
    if sim.resource_flow.pending.is_empty() {
        return;
    }
    let at = sim.now_ms - sim.now_ms.rem_euclid(BUCKET_MS);
    match sim.store.record_flow(at, &sim.resource_flow.pending) {
        Ok(()) => {
            let farmed = sim.resource_flow.pending.values().map(|flow| flow.farmed);
            let farmed = farmed.sum();
            sim.resource_flow.pending.clear();
            if let Err(error) = sim.market.earn(farmed) {
                eprintln!("[market] filling the purse: {error:#}");
            }
        }
        Err(error) => eprintln!("[resources] saving totals: {error:#}"),
    }
}

/// Per map and resource: how many trees, rocks and creatures there are, and
/// how many could be used up per hour if each went the moment it came back.
pub(crate) fn capacity(sim: &Sim) -> Value {
    let mut result = Map::new();
    for region in regions::ALL {
        let mut row = Map::new();
        for (kind, _) in RESOURCES {
            let (count, per_hour) = if kind == ESSENCE {
                sim.monsters.essence_capacity(region)
            } else {
                sim.gathering
                    .capacity(region, kind, fastest_swing(sim, kind))
            };
            row.insert(
                kind.to_string(),
                json!({"count": count, "per_hour": per_hour}),
            );
        }
        result.insert(region.to_string(), Value::Object(row));
    }
    Value::Object(result)
}

/// Milliseconds between two hits with the fastest tool for a resource.
fn fastest_swing(sim: &Sim, kind: &str) -> i64 {
    sim.catalogs
        .items
        .equipment_snapshot()
        .values()
        .flat_map(|item| item.tiers.values())
        .filter(|tier| tier.stats.get("resource_type").and_then(Value::as_str) == Some(kind))
        .filter_map(|tier| tier.stat("gather_speed_ms"))
        .min()
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_are_kept_per_resource_and_map() {
        let mut flow = ResourceFlow::default();
        flow.farmed("wood", "pines", 3);
        flow.farmed("wood", "pines", 2);
        flow.spawned("wood", "pines", 1);
        flow.farmed(ESSENCE, "arena-1", 1);
        flow.farmed(ESSENCE, "arena-2", 1);
        flow.farmed("stone", "pines", 1);
        flow.spawned("ore", "pines", 0);
        assert_eq!(flow.pending.len(), 2);
        let wood = flow.pending[&("wood", "pines".to_string())];
        assert_eq!((wood.spawned, wood.finished, wood.farmed), (1, 2, 5));
        assert_eq!(flow.pending[&(ESSENCE, "arena".to_string())].farmed, 2);
    }
}
