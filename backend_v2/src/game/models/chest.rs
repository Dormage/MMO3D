//! An opened treasure chest: one shared container per chest actor.

use std::collections::BTreeSet;

use crate::game::models::inventory::BagItem;

/// Ticks between the first opening and the despawn: one minute at 100 Hz.
pub const LIFETIME: u64 = 6_000;

#[derive(Debug, Clone)]
pub struct Chest {
    pub tier: i32,
    pub opened: u64,
    pub despawn: u64,
    pub gold: i32,
    /// Entry ids are local to the chest. A taken item gets a bag uid.
    pub items: Vec<BagItem>,
    /// Characters with the window open.
    pub viewers: BTreeSet<i64>,
}

impl Chest {
    pub fn is_empty(&self) -> bool {
        self.gold == 0 && self.items.is_empty()
    }

    /// Number of entries, counting the gold as one.
    pub fn entries(&self) -> usize {
        self.items.len() + usize::from(self.gold > 0)
    }
}

/// `chest_t3` is tier 3.
pub fn tier_of(species: &str) -> Option<i32> {
    species
        .strip_prefix("chest_t")?
        .parse()
        .ok()
        .filter(|tier| (1..=6).contains(tier))
}
