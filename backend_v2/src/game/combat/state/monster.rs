//! Monster-only state that is not a stat or an effect.
//!
//! Generic code does not read these fields by species. A species file adds,
//! reads, and removes entries through the monster handler.

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MonsterMemory {
    /// A boss ward that restores health when the contract is not broken.
    Ward {
        owner: i64,
        end_tick: u64,
        seals: i32,
    },
    /// A second repair timer tied to a different attacker.
    Seal {
        owner: i64,
        end_tick: u64,
        remaining: i32,
    },
    /// A target held in place while the encounter runs.
    Prison {
        target: i64,
        end_tick: u64,
        seals: i32,
    },
    /// The collector keeps a share of damage until the contract ends.
    CollectorDebt {
        owner: i64,
        end_tick: u64,
    },
    Enraged,
    /// The monster has no target and is healing back to full health.
    Recovering,
    /// The monster lost its target and is walking back to its home point.
    Returning,
    /// Population `retaliation`: a slot was hit while idle. The lair uses
    /// this to wake, separate from the current target.
    Retaliating,
    /// Nova cadence and whether the running action is a nova.
    Nova {
        casts: i32,
        active: bool,
    },
    Timer {
        key: String,
        due_tick: u64,
    },
}

impl MonsterMemory {
    pub fn due(&self, now: u64) -> bool {
        match self {
            Self::Ward { end_tick, .. }
            | Self::Seal { end_tick, .. }
            | Self::Prison { end_tick, .. }
            | Self::CollectorDebt { end_tick, .. } => *end_tick != 0 && *end_tick <= now,
            Self::Timer { due_tick, .. } => *due_tick <= now,
            Self::Enraged
            | Self::Recovering
            | Self::Returning
            | Self::Retaliating
            | Self::Nova { .. } => false,
        }
    }
}
