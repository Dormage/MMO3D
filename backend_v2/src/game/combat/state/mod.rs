//! Plain combat data. These values do not look up content ids.

pub mod action;
pub mod actor;
pub mod effect;
pub mod hero;
pub mod encounter;
pub mod monster;
pub mod world;

pub use action::{
    AbilityPhase, ActionId, ActionSource, ActionState, DamageOrigin, DamageSpec, DamageType,
    HitReport, Mitigation,
};
pub use actor::{ActorKind, Combatant};
pub use effect::{ApplyOutcome, EffectApply, EffectId, EffectInstance, EffectRemoval, EffectSet};
pub use encounter::{CombatMode, DuelState, Encounter};
pub use monster::MonsterMemory;
pub use world::CombatWorld;
