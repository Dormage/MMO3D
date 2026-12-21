//! Damage over time effects.

use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::action::{DamageSpec, DamageType, Mitigation};
use crate::game::combat::state::effect::EffectInstance;

pub struct Dot;

impl EffectBehavior for Dot {
    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let key = effect.effect_id.clone();
        let amount = match key.as_str() {
            "burn" | "embercoil_burn" => 2 * effect.stacks,
            "bleed" => {
                let base =
                    1.max(ctx.target().map_or(0, |target| target.max_hp()) / 100) + effect.stacks;
                let multiplier = if ctx
                    .target()
                    .is_some_and(|target| target.has_tag(ctx.catalog, "deep_wound"))
                {
                    2
                } else {
                    1
                };
                base * multiplier
            }
            "poison_stack" => {
                let amount = effect.stacks;
                effect.stacks -= 1;
                amount
            }
            "curse_dot" => {
                let power = ctx.source().map_or(0, |source| source.attack_power());
                effect.stacks + power * (effect.tier + 1) / 20
            }
            _ => 0,
        };
        if amount <= 0 {
            return Vec::new();
        }
        let target_is_monster = ctx.target().is_some_and(|target| target.is_monster());
        let source_is_hero = ctx.source().is_some_and(|source| source.is_hero());
        let mut spec = DamageSpec::fixed(amount);
        spec.damage_type = if matches!(key.as_str(), "burn" | "embercoil_burn" | "curse_dot") {
            DamageType::Magical
        } else {
            DamageType::Physical
        };
        spec.mitigation = if target_is_monster {
            Mitigation::Direct
        } else if source_is_hero {
            Mitigation::Piercing
        } else {
            Mitigation::Direct
        };
        spec.lifesteal = target_is_monster && source_is_hero;
        spec.tags.push("dot".to_string());
        vec![ctx.damage_to(effect.target, spec)]
    }
}

pub static BEHAVIOR: Dot = Dot;
