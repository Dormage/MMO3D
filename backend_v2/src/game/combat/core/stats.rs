//! Ordered stat modifiers.
//!
//! The phase order stays close to the current MMO3D formulas. Base percentage
//! runs before flat values, percentage runs after flat, the minimum clamp runs
//! before the final percentage, and the final percentage runs last. That gives
//! defense its zero clamp before Iron Will and skill_power gets its combined
//! focus and disruption percentage.

use std::collections::BTreeMap;

use crate::game::combat::state::effect::EffectId;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Stat {
    MaxHp,
    AttackPower,
    Defense,
    SkillPower,
    CombatSpeed,
    CooldownReduction,
    MoveSpeed,
    BaseRegen,
    Lifesteal,
}

impl Stat {
    pub fn name(self) -> &'static str {
        match self {
            Self::MaxHp => "max_hp",
            Self::AttackPower => "attack_power",
            Self::Defense => "defense",
            Self::SkillPower => "skill_power",
            Self::CombatSpeed => "combat_speed",
            Self::CooldownReduction => "cooldown_reduction",
            Self::MoveSpeed => "move_speed",
            Self::BaseRegen => "base_regen",
            Self::Lifesteal => "lifesteal",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StatPhase {
    /// Add to the base value.
    Base,
    /// Multiply the base value before flat values. Rounded to nearest.
    BasePercent,
    /// Add after the base percentage.
    Flat,
    /// Multiply after flat values. Integer division, sum of modifiers.
    Percent,
    /// Raise the value to at least this amount.
    ClampMin,
    /// Multiply after the clamp. Integer division, sum of modifiers.
    FinalPercent,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ModifierSource {
    Base,
    Equipment,
    Effect(EffectId),
    Environment,
}

#[derive(Debug, Clone)]
pub struct StatModifier {
    pub stat: Stat,
    pub phase: StatPhase,
    pub value: i32,
    pub source: ModifierSource,
}

/// Base values and ordered modifiers for one actor.
#[derive(Debug, Clone, Default)]
pub struct StatSheet {
    base: BTreeMap<Stat, i32>,
    modifiers: Vec<StatModifier>,
}

impl StatSheet {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn set_base(&mut self, stat: Stat, value: i32) {
        self.base.insert(stat, value);
    }

    pub fn get_base(&self, stat: Stat) -> i32 {
        self.base.get(&stat).copied().unwrap_or(0)
    }

    pub fn add(&mut self, stat: Stat, phase: StatPhase, value: i32, source: ModifierSource) {
        self.modifiers.push(StatModifier {
            stat,
            phase,
            value,
            source,
        });
    }

    pub fn modifiers(&self) -> &[StatModifier] {
        &self.modifiers
    }

    /// Forget what effects changed. Percentages from worn gear stay.
    pub fn clear_effects(&mut self) {
        self.modifiers
            .retain(|modifier| modifier.source == ModifierSource::Equipment);
    }

    pub fn resolve(&self, stat: Stat) -> i32 {
        let mut value = self.get_base(stat);
        let base_percent: i32 = self.sum(stat, StatPhase::BasePercent);
        if base_percent != 0 {
            let factor = (100 + base_percent).max(0);
            value = ((value as f64) * factor as f64 / 100.0).round() as i32;
        }
        value = value.saturating_add(self.sum(stat, StatPhase::Flat));
        let percent = self.sum(stat, StatPhase::Percent);
        if percent != 0 {
            let factor = (100 + percent).max(0);
            value = value.saturating_mul(factor) / 100;
        }
        let clamp = if self.has(stat, StatPhase::ClampMin) {
            self.sum(stat, StatPhase::ClampMin)
        } else {
            default_clamp(stat)
        };
        value = value.max(clamp);
        let final_percent = self.sum(stat, StatPhase::FinalPercent);
        if final_percent != 0 {
            let factor = (100 + final_percent).max(0);
            value = value.saturating_mul(factor) / 100;
        }
        if stat == Stat::CooldownReduction {
            value = value.clamp(0, 40);
        }
        value
    }

    fn sum(&self, stat: Stat, phase: StatPhase) -> i32 {
        self.modifiers
            .iter()
            .filter(|modifier| modifier.stat == stat && modifier.phase == phase)
            .fold(0i32, |total, modifier| total.saturating_add(modifier.value))
    }

    fn has(&self, stat: Stat, phase: StatPhase) -> bool {
        self.modifiers
            .iter()
            .any(|modifier| modifier.stat == stat && modifier.phase == phase)
    }
}

fn default_clamp(stat: Stat) -> i32 {
    match stat {
        Stat::MaxHp => 1,
        Stat::CombatSpeed => 1,
        Stat::AttackPower
        | Stat::Defense
        | Stat::SkillPower
        | Stat::CooldownReduction
        | Stat::MoveSpeed
        | Stat::BaseRegen
        | Stat::Lifesteal => 0,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn defense_clamps_before_final_percent() {
        let mut sheet = StatSheet::new();
        sheet.set_base(Stat::Defense, 10);
        sheet.add(
            Stat::Defense,
            StatPhase::Flat,
            -30,
            ModifierSource::Effect(1),
        );
        sheet.add(Stat::Defense, StatPhase::ClampMin, 0, ModifierSource::Base);
        sheet.add(
            Stat::Defense,
            StatPhase::FinalPercent,
            5,
            ModifierSource::Effect(2),
        );
        assert_eq!(sheet.resolve(Stat::Defense), 0);
    }

    #[test]
    fn negative_percent_factors_clamp_at_zero() {
        let mut sheet = StatSheet::new();
        sheet.set_base(Stat::AttackPower, 10);
        sheet.add(
            Stat::AttackPower,
            StatPhase::Percent,
            -150,
            ModifierSource::Effect(1),
        );
        assert_eq!(sheet.resolve(Stat::AttackPower), 0);

        let mut base = StatSheet::new();
        base.set_base(Stat::AttackPower, 10);
        base.add(
            Stat::AttackPower,
            StatPhase::BasePercent,
            -150,
            ModifierSource::Equipment,
        );
        assert_eq!(base.resolve(Stat::AttackPower), 0);

        let mut final_percent = StatSheet::new();
        final_percent.set_base(Stat::AttackPower, 10);
        final_percent.add(
            Stat::AttackPower,
            StatPhase::FinalPercent,
            -150,
            ModifierSource::Effect(2),
        );
        assert_eq!(final_percent.resolve(Stat::AttackPower), 0);
    }

    #[test]
    fn attack_applies_base_percent_then_flat_then_final_percent() {
        let mut sheet = StatSheet::new();
        sheet.set_base(Stat::AttackPower, 10);
        sheet.add(
            Stat::AttackPower,
            StatPhase::BasePercent,
            50,
            ModifierSource::Equipment,
        );
        sheet.add(
            Stat::AttackPower,
            StatPhase::Flat,
            4,
            ModifierSource::Effect(1),
        );
        sheet.add(
            Stat::AttackPower,
            StatPhase::FinalPercent,
            5,
            ModifierSource::Effect(2),
        );
        assert_eq!(sheet.resolve(Stat::AttackPower), 19);
    }

    #[test]
    fn skill_power_combines_focus_and_disruption_before_clamp() {
        let mut sheet = StatSheet::new();
        sheet.set_base(Stat::SkillPower, 10);
        sheet.add(
            Stat::SkillPower,
            StatPhase::Percent,
            10,
            ModifierSource::Effect(1),
        );
        sheet.add(
            Stat::SkillPower,
            StatPhase::Percent,
            -15,
            ModifierSource::Effect(2),
        );
        sheet.add(
            Stat::SkillPower,
            StatPhase::ClampMin,
            0,
            ModifierSource::Base,
        );
        assert_eq!(sheet.resolve(Stat::SkillPower), 9);
    }
}
