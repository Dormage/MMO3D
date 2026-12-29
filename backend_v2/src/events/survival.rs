//! Timed survival arena triggers.
//!
//! The arena service owns the run, while every state change starts from one of
//! these events. Damage and kills are reported after the combat pipeline has
//! already applied them, so the score follows what actually reached a monster.

use crate::events::macros::event_enum;

/// How a survival run ended. The wire codes match the Java result packet.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SurvivalOutcome {
    Survived,
    Defeated,
}

impl SurvivalOutcome {
    pub fn code(self) -> u8 {
        match self {
            Self::Survived => 1,
            Self::Defeated => 2,
        }
    }
}

event_enum! {
    /// Timed PvE arena timers, scores, and lifecycle requests.
    pub enum SurvivalEvent ["survival"] {
        /// A player at the desk asked to enter a run.
        /// `detailed` clients understand the full statistics.
        Start = "start" {
            player: i64,
            detailed: bool,
        },
        /// Deadline check at cleanup.
        After = "after" {
            tick: u64,
        },
        /// Final damage reported after a hit lands on or by an arena hero.
        Damage = "damage" {
            source: i64,
            target: i64,
            amount: i32,
        },
        /// A monster in a run died. The slot is replaced while the run is active.
        Kill = "kill" {
            run: i64,
            actor: i64,
            killer: Option<i64>,
        },
        /// Refill one monster slot.
        Spawn = "spawn" {
            run: i64,
            slot: usize,
        },
        /// The run ended because its timer elapsed or the player fell.
        Finish = "finish" {
            run: i64,
            outcome: SurvivalOutcome,
        },
        /// The client closed the result and the player should return to town.
        Acknowledge = "acknowledge" {
            run: i64,
        },
        /// The result was never acknowledged.
        SafetyTimeout = "safety_timeout" {
            run: i64,
        },
    }
}
