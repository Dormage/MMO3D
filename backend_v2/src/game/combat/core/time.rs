//! Tick and millisecond helpers.
//!
//! The simulation tick is 10 ms. MMO data uses milliseconds, so every combat
//! file converts through these helpers instead of dividing on its own.

use crate::game::combat::state::actor::Combatant;

pub const TICK_MS: u64 = 10;

/// Convert a duration in milliseconds to ticks at the actor's combat speed.
/// This matches the current `Hero::adjusted` formula.
pub fn adjusted_ticks(ms: i32, combat_speed: i32) -> u64 {
    (ms as i64 * 10 / combat_speed.max(10) as i64).max(0) as u64
}

pub fn adjusted_ticks_for(actor: &Combatant, ms: i32) -> u64 {
    adjusted_ticks(ms, actor.combat_speed())
}

/// Convert an ability cooldown to ticks using the current cooldown reduction
/// formula. `reduction` is the resolved cooldown reduction stat.
pub fn cooldown_ticks(ms: i32, reduction: i32) -> u64 {
    (ms as i64 * (100 - reduction).max(10) as i64 / 1000).max(0) as u64
}

/// Global cooldown in ticks. The current server always gives it at least one
/// tick.
pub fn gcd_ticks(ms: i32, reduction: i32) -> u64 {
    cooldown_ticks(ms, reduction).max(1)
}

/// Effect cadence in ticks. The catalog stores `period_ms`, which is already
/// the runtime cadence. `tick_interval_ms` stays content metadata.
pub fn period_ticks(period_ms: i32) -> u64 {
    (period_ms.max(0) as u64).div_ceil(TICK_MS)
}

pub fn duration_ticks(duration_ms: i32) -> u64 {
    (duration_ms.max(0) as u64).div_ceil(TICK_MS)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adjusted_time_matches_combat_speed() {
        assert_eq!(adjusted_ticks(1500, 100), 150);
        assert_eq!(adjusted_ticks(1500, 150), 100);
        assert_eq!(adjusted_ticks(1500, 10), 1500);
        assert_eq!(adjusted_ticks(-1, 100), 0);
    }

    #[test]
    fn cooldown_uses_cooldown_reduction_and_floor() {
        assert_eq!(cooldown_ticks(5000, 0), 500);
        assert_eq!(cooldown_ticks(5000, 20), 400);
        assert_eq!(cooldown_ticks(5000, 200), 50);
        assert_eq!(gcd_ticks(500, 0), 50);
        assert_eq!(gcd_ticks(0, 0), 1);
    }

    #[test]
    fn effect_period_uses_the_runtime_cadence() {
        assert_eq!(period_ticks(100), 10);
        assert_eq!(period_ticks(300), 30);
        assert_eq!(period_ticks(50), 5);
        assert_eq!(period_ticks(0), 0);
    }
}
