//! Displacement immunity blocks knockback and pull effects.

use crate::game::combat::effects::EffectBehavior;
use crate::game::combat::state::effect::EffectInstance;

pub struct DisplacementImmune;

impl EffectBehavior for DisplacementImmune {
    fn blocks_displacement(&self, _effect: &EffectInstance) -> bool {
        true
    }
}

pub static BEHAVIOR: DisplacementImmune = DisplacementImmune;
