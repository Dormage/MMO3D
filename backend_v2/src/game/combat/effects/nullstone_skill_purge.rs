//! Nullstone removes the first harmful non-control effect.

use crate::content::combat::StackScope;
use crate::events::Event;
use crate::game::combat::core::context::EffectCtx;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectApply;

pub struct NullstoneSkillPurge;

impl EffectBehavior for NullstoneSkillPurge {
    fn stack_scope(&self) -> StackScope { StackScope::PerTarget }

    fn on_apply(&self, ctx: &EffectCtx<'_>, incoming: &mut EffectApply) -> Vec<Event> {
        let Some(target) = ctx.actor(incoming.target) else {
            return Vec::new();
        };
        let first = target.effects.entries().iter().find(|effect| {
            if effect.has_tag("cc") || effect.has_tag("hard_control") {
                return false;
            }
            if effect.has_tag("debuff")
                || effect.has_tag("dot")
                || effect.has_tag("penalty")
            {
                return true;
            }
            ctx.definition(&effect.effect_id)
                .is_some_and(|definition| definition.target.eq_ignore_ascii_case("enemy"))
        });
        let Some(effect) = first else {
            return Vec::new();
        };
        vec![ctx.remove_effect(incoming.target, effect.id)]
    }
}

pub static BEHAVIOR: NullstoneSkillPurge = NullstoneSkillPurge;
