//! The combat actors and encounters owned by the simulation thread.

use indexmap::IndexMap;

use crate::game::combat::state::action::ActionId;
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::EffectId;
use crate::game::combat::state::encounter::{CombatMode, Encounter};

#[derive(Debug, Clone, Default)]
pub struct CombatWorld {
    pub actors: IndexMap<i64, Combatant>,
    pub encounters: IndexMap<String, Encounter>,
    next_action: ActionId,
    next_effect: EffectId,
}

impl CombatWorld {
    pub fn new() -> Self {
        Self {
            actors: IndexMap::new(),
            encounters: IndexMap::new(),
            next_action: 1,
            next_effect: 1,
        }
    }

    pub fn insert_actor(&mut self, actor: Combatant) -> Option<Combatant> {
        self.actors.insert(actor.id, actor)
    }

    pub fn remove_actor(&mut self, id: i64) -> Option<Combatant> {
        self.actors.shift_remove(&id)
    }

    pub fn actor(&self, id: i64) -> Option<&Combatant> {
        self.actors.get(&id)
    }

    pub fn actor_mut(&mut self, id: i64) -> Option<&mut Combatant> {
        self.actors.get_mut(&id)
    }

    pub fn alloc_action_id(&mut self) -> ActionId {
        let id = self.next_action;
        self.next_action += 1;
        id
    }

    pub fn alloc_effect_id(&mut self) -> EffectId {
        let id = self.next_effect;
        self.next_effect += 1;
        id
    }

    pub fn encounter(&self, id: &str) -> Option<&Encounter> {
        self.encounters.get(id)
    }

    pub fn encounter_mut(&mut self, id: &str) -> Option<&mut Encounter> {
        self.encounters.get_mut(id)
    }

    pub fn open_encounter(&mut self, id: impl Into<String>, region: impl Into<String>) {
        let id = id.into();
        self.encounters
            .entry(id.clone())
            .or_insert_with(|| Encounter::new(id, region, CombatMode::Open));
    }

    /// True when the two actors may damage each other under the current
    /// encounter rules. Monster and hero are always hostile. Two heroes are
    /// hostile only inside a duel or arena.
    pub fn hostile(&self, source: i64, target: i64) -> bool {
        let (Some(source), Some(target)) = (self.actor(source), self.actor(target)) else {
            return false;
        };
        if source.id == target.id || source.hp <= 0 || target.hp <= 0 {
            return false;
        }
        if source.is_hero() != target.is_hero() {
            return true;
        }
        self.encounters.values().any(|encounter| {
            encounter.contains(source.id)
                && encounter.contains(target.id)
                && matches!(encounter.mode, CombatMode::Duel | CombatMode::Arena)
        })
    }
}
