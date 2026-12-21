//! Longsword tier 1 basic attack.

use crate::events::event::Event;
use crate::game::combat::abilities::{AbilityBehavior, auto_attack};
use crate::game::combat::core::context::AbilityCtx;

pub struct LongswordT1;

impl AbilityBehavior for LongswordT1 {
    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        auto_attack::attack(ctx)
    }
}
