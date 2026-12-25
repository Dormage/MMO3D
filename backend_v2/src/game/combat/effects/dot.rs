//! Damage over time effects.

use crate::content::combat::{ConsumeTrigger, StackPolicy};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::action::{DamageSpec, DamageType, Mitigation};
use crate::game::combat::state::effect::EffectInstance;

pub struct Bleed;

impl EffectBehavior for Bleed {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        50
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("damage_amount_per_tick", 1)]
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let Some(target) = ctx.target() else {
            return Vec::new();
        };
        let one_percent = 1.max(target.max_hp() / 100);
        let mut damage = one_percent + effect.stacks;
        if target.count("deep_wound") > 0 {
            damage *= 2;
        }
        dot_damage(ctx, effect, damage, "bleed")
    }
}

pub struct Burn;

impl EffectBehavior for Burn {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        5
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("damage_amount_per_tick", 2)]
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let damage = effect.value("damage_amount_per_tick") * effect.stacks;
        dot_damage(ctx, effect, damage, "burn")
    }
}

pub struct EmbercoilBurn;

impl EffectBehavior for EmbercoilBurn {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnTick
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("damage_amount_per_tick", 2)]
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let damage = effect.value("damage_amount_per_tick") * effect.stacks;
        dot_damage(ctx, effect, damage, "embercoil_burn")
    }
}

pub struct PoisonStack;

impl EffectBehavior for PoisonStack {
    fn duration_ms(&self) -> i32 {
        5_000
    }
    fn tick_interval_ms(&self) -> i32 {
        1_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        50
    }
    fn consume_trigger(&self) -> ConsumeTrigger {
        ConsumeTrigger::OnTick
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[("damage_amount_per_tick", 1)]
    }

    fn is_expired(&self, effect: &EffectInstance, _now: u64) -> bool {
        effect.stacks <= 0
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let damage = effect.value("damage_amount_per_tick") * effect.stacks;
        dot_damage(ctx, effect, damage, "poison_stack")
    }
}

pub struct CurseDot;

impl EffectBehavior for CurseDot {
    fn duration_ms(&self) -> i32 {
        25_000
    }
    fn tick_interval_ms(&self) -> i32 {
        3_000
    }
    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::AddStack
    }
    fn max_stacks(&self) -> i32 {
        50
    }
    fn default_values(&self) -> &'static [(&'static str, i32)] {
        &[
            ("damage_amount_per_tick", 1),
            ("attack_power_scale_percent", 25),
        ]
    }

    fn on_tick(&self, ctx: &EffectCtx<'_>, effect: &mut EffectInstance) -> Vec<Event> {
        let Some(source) = ctx.source() else {
            return Vec::new();
        };
        let scale = match effect.value("attack_power_scale_percent") {
            value if value > 0 => value,
            _ => 25,
        };
        let damage = 1.max(effect.stacks + source.attack_power() * scale / 100);
        dot_damage(ctx, effect, damage, "curse_dot")
    }
}

fn dot_damage(ctx: &EffectCtx<'_>, effect: &EffectInstance, amount: i32, name: &str) -> Vec<Event> {
    if amount <= 0 || ctx.source().is_none() {
        return Vec::new();
    }
    let mut spec = DamageSpec::fixed(amount);
    spec.damage_type = match name {
        "burn" | "embercoil_burn" | "curse_dot" => DamageType::Magical,
        _ => DamageType::Physical,
    };
    spec.mitigation = Mitigation::Direct;
    spec.dot_source = true;
    spec.lifesteal = false;
    spec.tags.push("dot".to_string());
    vec![ctx.damage_to(effect.target, spec)]
}

pub static BLEED: Bleed = Bleed;
pub static BURN: Burn = Burn;
pub static EMBERCOIL_BURN: EmbercoilBurn = EmbercoilBurn;
pub static POISON_STACK: PoisonStack = PoisonStack;
pub static CURSE_DOT: CurseDot = CurseDot;
