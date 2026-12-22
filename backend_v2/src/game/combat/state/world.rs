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
    pub raid: crate::game::combat::raid::DragonRaid,
    next_action: ActionId,
    next_effect: EffectId,
}

impl CombatWorld {
    pub fn new() -> Self {
        Self {
            actors: IndexMap::new(),
            encounters: IndexMap::new(),
            raid: crate::game::combat::raid::DragonRaid::default(),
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

    /// Java keeps one combat map per region. The event world shares one map,
    /// so actors in different regions never fight.
    pub fn hostile(&self, source: i64, target: i64) -> bool {
        let (Some(source), Some(target)) = (self.actor(source), self.actor(target)) else {
            return false;
        };
        if source.id == target.id
            || source.hp <= 0
            || target.hp <= 0
            || source.spectating
            || target.spectating
        {
            return false;
        }
        if source.arena_match.is_some() || target.arena_match.is_some() {
            if source.arena_match != target.arena_match {
                return false;
            }
        } else if source.region.is_some()
            && target.region.is_some()
            && source.region != target.region
        {
            return false;
        }
        if source.is_hero() != target.is_hero() {
            return true;
        }
        let source_active = source.duel_start.is_some();
        let target_active = target.duel_start.is_some();
        if source_active || target_active {
            return source_active
                && target_active
                && source.opponent == Some(target.id)
                && target.opponent == Some(source.id);
        }
        let open_pvp = source.region.as_deref() == Some("graveyard")
            || (source.arena_match.is_some() && source.region.as_deref() == Some("arena"));
        open_pvp && (source.party.is_none() || source.party != target.party)
    }

    /// The signed source id Java stores on an effect. Internal effect sources
    /// are absolute actor ids; the wire carries hero sources positive and
    /// monster sources negative.
    pub fn wire_source(&self, id: i64) -> i64 {
        if self.actor(id).is_some_and(|actor| actor.is_monster()) {
            -id
        } else {
            id
        }
    }
}
