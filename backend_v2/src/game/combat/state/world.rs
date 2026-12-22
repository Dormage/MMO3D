//! The combat actors and encounters owned by the simulation thread.

use indexmap::IndexMap;

use crate::game::combat::state::action::ActionId;
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::EffectId;
use crate::game::combat::state::encounter::{CombatMode, Encounter};

#[derive(Debug, Clone)]
pub struct CombatWorld {
    pub actors: IndexMap<i64, Combatant>,
    pub encounters: IndexMap<String, Encounter>,
    pub raid: crate::game::combat::raid::DragonRaid,
    next_action: ActionId,
    next_effect: EffectId,
    next_hero_turn: u64,
    next_monster_turn: u64,
}

impl Default for CombatWorld {
    fn default() -> Self {
        Self::new()
    }
}

impl CombatWorld {
    pub fn new() -> Self {
        Self {
            actors: IndexMap::new(),
            encounters: IndexMap::new(),
            raid: crate::game::combat::raid::DragonRaid::default(),
            next_action: 1,
            next_effect: 1,
            next_hero_turn: 1,
            next_monster_turn: 1,
        }
    }

    pub fn insert_actor(&mut self, mut actor: Combatant) -> Option<Combatant> {
        let existing = self.actors.get(&actor.id);
        let same_scope = existing.is_some_and(|existing| {
            existing.region == actor.region && existing.arena_match == actor.arena_match
        });
        actor.turn_order = if let Some(existing) = existing.filter(|_| same_scope) {
            existing.turn_order
        } else if actor.is_hero() {
            let order = self.next_hero_turn;
            self.next_hero_turn += 1;
            order
        } else {
            let order = self.next_monster_turn;
            self.next_monster_turn += 1;
            order
        };
        self.actors.insert(actor.id, actor)
    }

    /// Java keeps heroes in one insertion-ordered map and monsters in another.
    /// The lane keeps every turn event of one actor ahead of the next actor's
    /// events while preserving the existing stage priorities inside a lane.
    pub fn turn_lane(&self, id: i64) -> Option<(u8, u64)> {
        let actor = self.actor(id)?;
        Some(if actor.is_hero() {
            (1, actor.turn_order)
        } else {
            (2, actor.turn_order)
        })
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

#[cfg(test)]
mod tests {
    use super::*;

    fn monster(id: i64) -> Combatant {
        Combatant::new_monster(id, "dummy", "Dummy", 100, 0.4, None, 1, 1, 1, 0)
    }

    #[test]
    fn turn_lanes_follow_java_hero_then_monster_map_order() {
        let mut world = CombatWorld::new();
        world.insert_actor(monster(10));
        world.insert_actor(Combatant::new_hero(20, "A", None));
        world.insert_actor(Combatant::new_hero(30, "B", None));
        world.insert_actor(monster(40));

        assert_eq!(world.turn_lane(20), Some((1, 1)));
        assert_eq!(world.turn_lane(30), Some((1, 2)));
        assert_eq!(world.turn_lane(10), Some((2, 1)));
        assert_eq!(world.turn_lane(40), Some((2, 2)));

        world.insert_actor(Combatant::new_hero(20, "A", None));
        assert_eq!(world.turn_lane(20), Some((1, 1)));

        world.remove_actor(20);
        world.insert_actor(Combatant::new_hero(20, "A", None));
        assert_eq!(world.turn_lane(20), Some((1, 3)));

        let mut moved = Combatant::new_hero(20, "A", None);
        moved.region = Some("town".to_string());
        world.insert_actor(moved);
        assert_eq!(world.turn_lane(20), Some((1, 4)));
    }
}
