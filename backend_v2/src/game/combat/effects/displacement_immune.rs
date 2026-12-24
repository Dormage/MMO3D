//! Displacement immunity blocks one forced movement and is consumed by a hit.

use crate::content::combat::ConsumeTrigger;
use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct DisplacementImmune;

impl EffectBehavior for DisplacementImmune {
    fn duration_ms(&self) -> i32 { 5_000 }
    fn consume_trigger(&self) -> ConsumeTrigger { ConsumeTrigger::OnHitTaken }

    fn blocks_displacement(&self, _effect: &EffectInstance) -> bool {
        true
    }
}

pub static BEHAVIOR: DisplacementImmune = DisplacementImmune;
