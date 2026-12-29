//! The combat actors and encounters owned by the simulation thread.

use std::collections::HashMap;

use indexmap::IndexMap;

use crate::game::combat::state::action::ActionId;
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::EffectId;
use crate::game::combat::state::encounter::{CombatMode, Encounter};
use crate::game::models::nav::Point;

const MONSTER_CELL_MM: i32 = 8_000;
const MONSTER_CLEARANCE_MM: i64 = 100;

type MonsterScopes = HashMap<String, HashMap<Option<i64>, HashMap<(i32, i32), Vec<i64>>>>;

#[derive(Debug, Clone)]
pub struct CombatWorld {
    pub actors: IndexMap<i64, Combatant>,
    pub encounters: IndexMap<String, Encounter>,
    pub raid: crate::game::combat::raid::DragonRaid,
    monster_cells: MonsterCells,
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

/// Party members never fight each other in the open.
pub fn same_party(left: Option<u64>, right: Option<u64>) -> bool {
    left.is_some() && left == right
}

impl CombatWorld {
    pub fn new() -> Self {
        Self {
            actors: IndexMap::new(),
            encounters: IndexMap::new(),
            raid: crate::game::combat::raid::DragonRaid::default(),
            monster_cells: MonsterCells::default(),
            next_action: 1,
            next_effect: 1,
            next_hero_turn: 1,
            next_monster_turn: 1,
        }
    }

    pub fn insert_actor(&mut self, mut actor: Combatant) -> Option<Combatant> {
        let id = actor.id;
        let existing = self.actors.get(&id);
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
        self.monster_cells.remove(id);
        let replaced = self.actors.insert(id, actor);
        if self.monster_cells.built
            && let Some(actor) = self.actors.get(&id)
        {
            self.monster_cells.insert(actor);
        }
        replaced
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
        let removed = self.actors.shift_remove(&id);
        self.monster_cells.remove(id);
        removed
    }

    /// Build the monster collision cells once. Movement handlers call this
    /// before the first blocked step check and later mutations update the
    /// cells in place.
    pub fn ensure_monster_cells(&mut self) {
        if self.monster_cells.built {
            return;
        }
        self.monster_cells.rebuild(&self.actors);
    }

    /// Update one monster's collision cell after its movement or region changes.
    pub fn sync_monster_cell(&mut self, id: i64) {
        if !self.monster_cells.built {
            return;
        }
        let unchanged = self.actors.get(&id).is_some_and(|actor| {
            let Some(point) = actor_position(actor) else {
                return false;
            };
            self.monster_cells.entries.get(&id).is_some_and(|entry| {
                entry.region == actor.region.as_deref().unwrap_or("")
                    && entry.arena_match == actor.arena_match
                    && entry.cell == cell(point)
            })
        });
        if unchanged {
            return;
        }
        self.monster_cells.remove(id);
        if let Some(actor) = self.actors.get(&id) {
            self.monster_cells.insert(actor);
        }
    }

    /// True when moving this monster from `current` to `next` would crowd a
    /// live monster in the same region and arena.
    pub fn monster_blocked(&self, actor: i64, current: Point, next: Point) -> bool {
        let Some(monster) = self.actor(actor) else {
            return false;
        };
        if !self.monster_cells.built {
            return self
                .actors
                .values()
                .any(|other| blocks_monster(monster, other, current, next));
        }
        let Some(grid) = self
            .monster_cells
            .grid(monster.region.as_deref().unwrap_or(""), monster.arena_match)
        else {
            return false;
        };
        let search = radius_mm(monster) + self.monster_cells.max_radius_mm + MONSTER_CLEARANCE_MM;
        let cell_size = i64::from(MONSTER_CELL_MM);
        let range = ((search + cell_size - 1) / cell_size) as i32;
        let (cell_x, cell_y) = cell(next);
        for dx in -range..=range {
            for dy in -range..=range {
                let Some(ids) = grid.get(&(cell_x + dx, cell_y + dy)) else {
                    continue;
                };
                for id in ids {
                    let Some(other) = self.actor(*id) else {
                        continue;
                    };
                    if blocks_monster(monster, other, current, next) {
                        return true;
                    }
                }
            }
        }
        false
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
            return !source.safe && !target.safe;
        }
        if self.dueling(source.id, target.id) {
            return true;
        }
        if source.arena_team != 0 && target.arena_team != 0 {
            // A ranked match decides who fights together, not the party.
            return source.arena_team != target.arena_team;
        }
        // A duel gives no cover from other players in open PvP.
        source.in_open_pvp() && target.in_open_pvp() && !same_party(source.party, target.party)
    }

    /// True when these two heroes are in an accepted duel with each other.
    pub fn dueling(&self, left: i64, right: i64) -> bool {
        let fights = |id: i64, other: i64| {
            self.actor(id)
                .is_some_and(|actor| actor.duel_start.is_some() && actor.opponent == Some(other))
        };
        fights(left, right) && fights(right, left)
    }

    /// True when a safe zone stops these two from hurting each other. Two
    /// heroes in a duel agreed to fight, so a zone does not stop them.
    pub fn sheltered(&self, source: i64, target: i64) -> bool {
        let (Some(from), Some(to)) = (self.actor(source), self.actor(target)) else {
            return false;
        };
        source != target && (from.safe || to.safe) && !self.dueling(source, target)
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

#[derive(Debug, Clone, Default)]
struct MonsterCells {
    built: bool,
    scopes: MonsterScopes,
    entries: HashMap<i64, MonsterCell>,
    max_radius_mm: i64,
}

#[derive(Debug, Clone)]
struct MonsterCell {
    region: String,
    arena_match: Option<i64>,
    cell: (i32, i32),
}

impl MonsterCells {
    fn rebuild(&mut self, actors: &IndexMap<i64, Combatant>) {
        self.scopes.clear();
        self.entries.clear();
        self.max_radius_mm = 0;
        for actor in actors.values() {
            self.insert(actor);
        }
        self.built = true;
    }

    fn insert(&mut self, actor: &Combatant) {
        if !actor.is_monster() {
            return;
        }
        let Some(point) = actor_position(actor) else {
            return;
        };
        let region = actor.region.clone().unwrap_or_default();
        let position = cell(point);
        let radius = radius_mm(actor);
        let entry = MonsterCell {
            region: region.clone(),
            arena_match: actor.arena_match,
            cell: position,
        };
        self.entries.insert(actor.id, entry);
        self.scopes
            .entry(region)
            .or_default()
            .entry(actor.arena_match)
            .or_default()
            .entry(position)
            .or_default()
            .push(actor.id);
        self.max_radius_mm = self.max_radius_mm.max(radius);
    }

    fn remove(&mut self, id: i64) {
        let Some(entry) = self.entries.remove(&id) else {
            return;
        };
        let mut remove_region = false;
        if let Some(arenas) = self.scopes.get_mut(&entry.region) {
            let mut remove_arena = false;
            if let Some(cells) = arenas.get_mut(&entry.arena_match) {
                if let Some(ids) = cells.get_mut(&entry.cell) {
                    if let Some(index) = ids.iter().position(|other| *other == id) {
                        ids.swap_remove(index);
                    }
                    if ids.is_empty() {
                        cells.remove(&entry.cell);
                    }
                }
                remove_arena = cells.is_empty();
            }
            if remove_arena {
                arenas.remove(&entry.arena_match);
            }
            remove_region = arenas.is_empty();
        }
        if remove_region {
            self.scopes.remove(&entry.region);
        }
    }

    fn grid(
        &self,
        region: &str,
        arena_match: Option<i64>,
    ) -> Option<&HashMap<(i32, i32), Vec<i64>>> {
        self.scopes.get(region)?.get(&arena_match)
    }
}

fn blocks_monster(monster: &Combatant, other: &Combatant, current: Point, next: Point) -> bool {
    if other.id == monster.id || !other.is_monster() || other.dead || other.hp <= 0 {
        return false;
    }
    if other.region != monster.region || other.arena_match != monster.arena_match {
        return false;
    }
    let Some(other_movement) = other.movement.as_ref() else {
        return false;
    };
    let other_point = other_movement.position();
    let gap = radius_mm(monster) + radius_mm(other) + MONSTER_CLEARANCE_MM;
    let next_squared = distance_squared_mm(next, other_point);
    let current_squared = distance_squared_mm(current, other_point);
    next_squared < gap * gap && next_squared < current_squared
}

fn actor_position(actor: &Combatant) -> Option<Point> {
    actor
        .movement
        .as_ref()
        .map(|movement| movement.position())
        .or(actor.point)
}

fn radius_mm(actor: &Combatant) -> i64 {
    (actor.radius * 1000.0).round() as i64
}

fn cell(point: Point) -> (i32, i32) {
    (
        point.x.div_euclid(MONSTER_CELL_MM),
        point.y.div_euclid(MONSTER_CELL_MM),
    )
}

fn distance_squared_mm(a: Point, b: Point) -> i64 {
    let height = a.height as i64 - b.height as i64;
    a.horizontal().distance_squared(b.horizontal()) + height * height
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::game::models::movement::MovementState;

    fn monster(id: i64) -> Combatant {
        Combatant::new_monster(id, "dummy", "Dummy", 100, 0.4, None, 1, 1, 1, 0)
    }

    fn placed_monster(id: i64, point: Point, radius: f64) -> Combatant {
        let mut monster =
            Combatant::new_monster(id, "dummy", "Dummy", 100, radius, Some(point), 1, 1, 1, 0);
        monster.region = Some("town".to_string());
        monster.movement = Some(MovementState::new(point, 2).unwrap());
        monster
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

    #[test]
    fn monster_cells_need_a_sync_after_a_direct_move() {
        let mut world = CombatWorld::new();
        world.insert_actor(placed_monster(50, Point::new(0, 0, 0), 0.4));
        world.insert_actor(placed_monster(60, Point::new(30000, 0, 0), 0.4));
        world.ensure_monster_cells();
        assert!(!world.monster_blocked(50, Point::new(0, 0, 0), Point::new(3000, 0, 0)));

        world.actor_mut(60).unwrap().movement =
            Some(MovementState::new(Point::new(3000, 0, 0), 2).unwrap());
        assert!(!world.monster_blocked(50, Point::new(0, 0, 0), Point::new(3000, 0, 0)));
        world.sync_monster_cell(60);
        assert!(world.monster_blocked(50, Point::new(0, 0, 0), Point::new(3000, 0, 0)));
    }

    #[test]
    fn monster_cells_find_blockers_across_a_cell_boundary() {
        let mut world = CombatWorld::new();
        world.insert_actor(placed_monster(50, Point::new(0, 0, 0), 3.0));
        world.insert_actor(placed_monster(60, Point::new(9000, 0, 0), 3.0));
        world.ensure_monster_cells();
        assert!(world.monster_blocked(50, Point::new(0, 0, 0), Point::new(5000, 0, 0)));
    }
}
