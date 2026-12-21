//! Per-species monster decisions.
//!
//! Core code owns action timing, range checks, area damage, and the monster
//! memory container. A species file only decides what the monster wants to do
//! next.

use crate::content::combat::{CombatCatalog, MonsterDef};
use crate::game::combat::core::geometry::{distance, in_range};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::world::CombatWorld;

#[derive(Clone, Copy)]
pub struct MonsterCtx<'a> {
    pub world: &'a CombatWorld,
    pub catalog: &'a CombatCatalog,
    pub actor: i64,
    pub target: Option<i64>,
    pub now: u64,
}

impl<'a> MonsterCtx<'a> {
    pub fn actor(&self) -> Option<&'a Combatant> {
        self.world.actor(self.actor)
    }

    pub fn target(&self) -> Option<&'a Combatant> {
        self.target.and_then(|target| self.world.actor(target))
    }

    pub fn definition(&self) -> Option<&'a MonsterDef> {
        let actor = self.actor()?;
        self.catalog.monster(actor.species()?)
    }

    pub fn distance(&self) -> Option<f64> {
        let actor = self.actor()?;
        let target = self.target()?;
        Some(distance(actor.point?, target.point?))
    }

    pub fn in_reach(&self, range: f64) -> bool {
        let Some(actor) = self.actor() else {
            return false;
        };
        let Some(target) = self.target() else {
            return false;
        };
        let (Some(actor_point), Some(target_point)) = (actor.point, target.point) else {
            return false;
        };
        in_range(actor_point, target_point, target.radius, range)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MonsterStep {
    Wait,
    Chase,
    Attack {
        ability_key: String,
        target: i64,
    },
    Skill {
        ability_key: String,
        target: Option<i64>,
    },
}

pub trait MonsterBehavior: Sync {
    fn think(&self, _ctx: &MonsterCtx<'_>) -> MonsterStep {
        MonsterStep::Wait
    }
}

static REGISTRY: &[(&str, &dyn MonsterBehavior)] = &[];

pub fn get(species: &str) -> Option<&'static dyn MonsterBehavior> {
    REGISTRY
        .iter()
        .find(|(name, _)| *name == species)
        .map(|(_, behavior)| *behavior)
}

/// The shared decision used by monsters without a species override.
pub fn default_step(ctx: &MonsterCtx<'_>) -> MonsterStep {
    let Some(definition) = ctx.definition() else {
        return MonsterStep::Wait;
    };
    let Some(target) = ctx.target() else {
        return MonsterStep::Wait;
    };
    if !ctx.in_reach(definition.reach) {
        return MonsterStep::Chase;
    }
    let Some(actor) = ctx.actor() else {
        return MonsterStep::Wait;
    };
    for key in &definition.skills {
        let Some(ability) = ctx.catalog.ability(key) else {
            continue;
        };
        if actor.cooldowns.get(key).copied().unwrap_or(0) > ctx.now {
            continue;
        }
        let range = definition.reach.min(f64::from(ability.trigger_range));
        if ctx.in_reach(range) {
            return MonsterStep::Skill {
                ability_key: key.clone(),
                target: Some(target.id),
            };
        }
    }
    MonsterStep::Attack {
        ability_key: definition.basic.clone(),
        target: target.id,
    }
}
