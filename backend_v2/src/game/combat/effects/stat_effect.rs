//! Generic stat modifiers for effects that carry structured values.

use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct StatEffect;

impl EffectBehavior for StatEffect {
    fn modify_stats(&self, _ctx: &EffectCtx<'_>, effect: &EffectInstance, out: &mut StatSheet) {
        apply(effect, out);
    }
}

pub fn apply(effect: &EffectInstance, out: &mut StatSheet) {
    for (key, value) in &effect.values {
        let Some((stat_name, phase_name)) = key.split_once(':') else {
            continue;
        };
        let (Some(stat), Some(phase)) = (parse_stat(stat_name), parse_phase(phase_name)) else {
            continue;
        };
        let amount = value.saturating_mul(effect.stacks);
        if amount != 0 {
            out.add(stat, phase, amount, ModifierSource::Effect(effect.id));
        }
    }
}

fn parse_stat(name: &str) -> Option<Stat> {
    Some(match name {
        "max_hp" => Stat::MaxHp,
        "attack_power" => Stat::AttackPower,
        "defense" => Stat::Defense,
        "skill_power" => Stat::SkillPower,
        "combat_speed" => Stat::CombatSpeed,
        "cooldown_reduction" => Stat::CooldownReduction,
        "move_speed" => Stat::MoveSpeed,
        "base_regen" => Stat::BaseRegen,
        "lifesteal" => Stat::Lifesteal,
        _ => return None,
    })
}

fn parse_phase(name: &str) -> Option<StatPhase> {
    Some(match name {
        "base" => StatPhase::Base,
        "base_percent" => StatPhase::BasePercent,
        "flat" => StatPhase::Flat,
        "percent" => StatPhase::Percent,
        "clamp_min" => StatPhase::ClampMin,
        "final_percent" => StatPhase::FinalPercent,
        _ => return None,
    })
}

pub static BEHAVIOR: StatEffect = StatEffect;
