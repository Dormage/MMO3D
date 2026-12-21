//! Nullstone removes one debuff after a weapon skill.

use crate::content::combat::{StackScope, Trigger};
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::{EffectId, EffectInstance};

pub struct NullstoneAmulet;

impl EffectBehavior for NullstoneAmulet {
    fn on_trigger(
        &self,
        ctx: &EffectCtx<'_>,
        effect: &EffectInstance,
        trigger: Trigger,
    ) -> Vec<Event> {
        if trigger != Trigger::SkillCast || ctx.slot != 1 {
            return Vec::new();
        }
        let Some(hero) = ctx.source() else {
            return Vec::new();
        };
        let first: Option<(u64, EffectId)> = hero
            .effects
            .entries()
            .iter()
            .filter(|active| {
                !active.carrier
                    && !active.has_tag("passive")
                    && (active.scope == StackScope::PerSource
                        || active.has_tag("soft_debuff")
                        || active.effect_id == "lunge_recovery")
            })
            .map(|active| (active.order, active.id))
            .min_by_key(|(order, _)| *order);
        let Some((_, instance)) = first else {
            return Vec::new();
        };
        vec![
            ctx.remove_effect(effect.target, instance),
            ctx.accessory(effect),
        ]
    }
}

pub static BEHAVIOR: NullstoneAmulet = NullstoneAmulet;
