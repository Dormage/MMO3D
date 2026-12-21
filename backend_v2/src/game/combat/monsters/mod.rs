//! Per-species monster decisions.
//!
//! Core code owns action timing, range checks, area damage, and the monster
//! memory container. A species file only decides what the monster wants to do
//! next.

use crate::content::combat::{CombatCatalog, MonsterDef};
use crate::game::combat::core::geometry::distance;
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::world::CombatWorld;

#[derive(Clone, Copy)]
pub struct MonsterCtx<'a> {
    pub world: &'a CombatWorld,
    pub catalog: &'a CombatCatalog,
    pub actor: i64,
    pub target: Option<i64>,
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
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MonsterStep {
    Wait,
    Chase,
    Attack {
        ability_key: &'static str,
        target: i64,
    },
    Skill {
        ability_key: &'static str,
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
