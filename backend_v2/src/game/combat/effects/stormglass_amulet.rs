//! Stormglass adds a direct bonus after each basic attack.

use crate::content::combat::Trigger;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::action::{DamageOrigin, DamageSpec, Mitigation};
use crate::game::combat::state::effect::EffectInstance;

pub struct StormglassAmulet;

impl EffectBehavior for StormglassAmulet {
    fn trigger(&self) -> Option<Trigger> {
        Some(Trigger::Hit)
    }

    fn on_trigger(
        &self,
        ctx: &EffectCtx<'_>,
        effect: &EffectInstance,
        trigger: Trigger,
    ) -> Vec<Event> {
        if trigger != Trigger::Hit || ctx.slot != 0 {
            return Vec::new();
        }
        if ctx
            .target()
            .is_none_or(|target| target.dead || target.hp <= 0)
        {
            return Vec::new();
        }
        let percent = 10 + 5 * effect.tier;
        let bonus = (ctx.raw * percent + 99) / 100;
        if bonus <= 0 {
            return Vec::new();
        }
        let mut spec = DamageSpec::fixed(bonus);
        spec.mitigation = Mitigation::Direct;
        spec.dot_source = true;
        spec.origin = DamageOrigin::Ability {
            action_id: ctx.action_id,
            key: ctx.ability_key.to_string(),
            hit: ctx.hit,
        };
        spec.hit = ctx.hit;
        spec.total_hits = ctx.total_hits;
        spec.final_request = ctx.final_request;
        spec.slot = ctx.slot;
        spec.tags.push("bonus".to_string());
        let mut events = Vec::new();
        if ctx.world.hostile(ctx.source, ctx.target) {
            events.push(ctx.accessory(effect));
        }
        events.push(ctx.damage_to(ctx.target, spec));
        events
    }
}

pub static BEHAVIOR: StormglassAmulet = StormglassAmulet;
