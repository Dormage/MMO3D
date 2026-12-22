//! Tick and millisecond helpers.
//!
//! The simulation tick is 10 ms. MMO data uses milliseconds, so every combat
//! file converts through these helpers instead of dividing on its own.

use crate::content::combat::{AbilityDef, MonsterDef};
use crate::game::combat::state::actor::Combatant;

pub const TICK_MS: u64 = 10;
pub const BATTLE_STEP_TICKS: u64 = 5;

/// First battle step at or after `tick`.
///
/// Java processes combat turns, effects, and action phases only in
/// `Battle.step`, which runs on multiples of five ticks.
pub fn step_ceiling(tick: u64) -> u64 {
    tick.div_ceil(BATTLE_STEP_TICKS) * BATTLE_STEP_TICKS
}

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

/// Monster windup and interval in ticks. The old runtime first truncates the
/// millisecond fields to ticks, then applies combat speed, clamps the windup
/// to five ticks, and rounds the windup up to a multiple of five.
pub fn monster_attack_timing(
    monster: &MonsterDef,
    ability: &AbilityDef,
    actor: &Combatant,
    basic: bool,
    nova: bool,
) -> (u64, u64) {
    let enraged = actor.hp * 2 <= actor.original_max_hp;
    let mut delay = if enraged && monster.enraged_windup_ms > 0 {
        monster.enraged_windup_ms / 10
    } else {
        monster.windup_ms / 10
    };
    let mut interval = if enraged && monster.enraged_interval_ms > 0 {
        monster.enraged_interval_ms / 10
    } else {
        monster.interval_ms / 10
    };
    if nova {
        delay = if monster.nova_windup_ms > 0 {
            monster.nova_windup_ms / 10
        } else {
            delay + 45
        };
    }
    if delay == 0 {
        delay = (ability.cast_time_ms + ability.execution_time_ms) / 10;
    }
    let speed = actor.combat_speed().max(1);
    delay = (delay * 100 / speed).max(5);
    delay = (delay + 4) / 5 * 5;
    if interval == 0 {
        interval = if basic { 150 } else { 250 };
    }
    interval = (interval * 100 / speed).max(delay + 5);
    (delay.max(5) as u64, interval.max(5) as u64)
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
