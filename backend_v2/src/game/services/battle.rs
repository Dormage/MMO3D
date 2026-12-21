//! Regional combat. This is a port of Java `Battle` and is driven only by
//! event handlers; it never reads a socket or opens the database.

use std::collections::BTreeMap;

use indexmap::IndexMap;
use serde_json::Value;

use crate::content::items::ItemCatalog;
use crate::content::monsters::{Ability, MonsterCatalog};
use crate::content::regions;
use crate::game::models::combat::{
    Cast, Effect, EffectView, Frame, Hero, Mob, SHIELDS, SLOTS, SOFT_DEBUFFS, STACKS, SourceEffect,
    Status, Unit, Windup, base_key, combat_event, distance, key_tier, per_source, period,
};
use crate::game::models::nav::Point;
use crate::game::models::position::WorldPosition;
use crate::game::services::world::{World, WorldResult};
use crate::sim::state::Sim;

#[derive(Debug, Default)]
pub struct Battles {
    pub regions: BTreeMap<String, BattleState>,
}

impl Battles {
    pub fn new() -> Self {
        let mut regions = BTreeMap::new();
        for region in regions::ALL {
            regions.insert(region.to_string(), BattleState::new(region));
        }
        Self { regions }
    }
}

#[derive(Debug)]
pub struct BattleState {
    pub region: String,
    pub mobs: IndexMap<i64, Mob>,
    pub events: Vec<Value>,
    pub now: i64,
    pub settled: bool,
    pub signals: Vec<BattleSignal>,
}

impl BattleState {
    fn new(region: &str) -> Self {
        Self {
            region: region.to_string(),
            mobs: IndexMap::new(),
            events: Vec::new(),
            now: 0,
            settled: false,
            signals: Vec::new(),
        }
    }
}

#[derive(Debug, Clone)]
pub enum BattleSignal {
    MonsterDefeated {
        hero: i64,
        species: String,
        point: Point,
        anchor: Point,
    },
}

pub enum Actor<'a> {
    Hero(&'a mut Hero),
    Mob(&'a mut Mob),
}

impl Actor<'_> {
    fn unit(&self) -> &Unit {
        match self {
            Self::Hero(hero) => &hero.unit,
            Self::Mob(mob) => &mob.unit,
        }
    }

    fn unit_mut(&mut self) -> &mut Unit {
        match self {
            Self::Hero(hero) => &mut hero.unit,
            Self::Mob(mob) => &mut mob.unit,
        }
    }

    fn id(&self) -> i64 {
        self.unit().id
    }

    fn source_id(&self) -> i64 {
        self.unit().source_id()
    }

    fn hero(&self) -> Option<&Hero> {
        match self {
            Self::Hero(hero) => Some(hero),
            Self::Mob(_) => None,
        }
    }

    fn hero_mut(&mut self) -> Option<&mut Hero> {
        match self {
            Self::Hero(hero) => Some(hero),
            Self::Mob(_) => None,
        }
    }

    fn mob(&self) -> Option<&Mob> {
        match self {
            Self::Hero(_) => None,
            Self::Mob(mob) => Some(mob),
        }
    }

    fn mob_mut(&mut self) -> Option<&mut Mob> {
        match self {
            Self::Hero(_) => None,
            Self::Mob(mob) => Some(mob),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Victim {
    Hero(i64),
    Mob(i64),
}

pub struct Ctx<'a> {
    pub battle: &'a mut BattleState,
    pub heroes: &'a mut IndexMap<i64, Hero>,
    pub world: &'a mut World,
    pub items: &'a ItemCatalog,
    pub monsters: &'a MonsterCatalog,
    pub members: Vec<i64>,
}

/// Run `f` against one region. The member list is the in-world, non-transferring
/// sessions in that region, matching Java's `battle.heroes` membership.
pub fn with<R>(sim: &mut Sim, region: &str, f: impl FnOnce(&mut Ctx<'_>) -> R) -> Option<R> {
    let transferring: Vec<i64> = sim
        .sessions
        .values()
        .filter(|session| session.transferring)
        .map(|session| session.character_id)
        .collect();
    let members: Vec<i64> = sim
        .heroes
        .keys()
        .copied()
        .filter(|id| {
            !transferring.contains(id)
                && sim
                    .world
                    .snapshot(*id)
                    .is_some_and(|snapshot| snapshot.region == region)
        })
        .collect();
    with_heroes(sim, region, members, f)
}

/// Like `with`, but for an explicit roster. Used when a transfer has already
/// moved the world position and only the old battle still has to release it.
pub fn with_heroes<R>(
    sim: &mut Sim,
    region: &str,
    members: Vec<i64>,
    f: impl FnOnce(&mut Ctx<'_>) -> R,
) -> Option<R> {
    let mut regional = IndexMap::new();
    for id in &members {
        if let Some(hero) = sim.heroes.shift_remove(id) {
            regional.insert(*id, hero);
        }
    }
    let result = {
        let Some(battle) = sim.battles.regions.get_mut(region) else {
            for (id, hero) in regional {
                sim.heroes.insert(id, hero);
            }
            return None;
        };
        let Sim {
            world, catalogs, ..
        } = sim;
        let catalogs = catalogs.clone();
        let mut ctx = Ctx {
            battle,
            heroes: &mut regional,
            world,
            items: &catalogs.items,
            monsters: &catalogs.monsters,
            members,
        };
        Some(f(&mut ctx))
    };
    for (id, hero) in regional {
        sim.heroes.insert(id, hero);
    }
    result
}

/// Java `leaveBattle`: settle a duel, cancel the cast, clear effects, and drop
/// the hero from the battle roster. The session keeps the hero object itself.
pub fn leave_battle(sim: &mut Sim, region: &str, id: i64) {
    let opponent = sim.heroes.get(&id).map(|hero| hero.opponent).unwrap_or(0);
    let mut members = vec![id];
    if opponent != 0 {
        members.push(opponent);
    }
    with_heroes(sim, region, members, |ctx| {
        if let Some(mut hero) = ctx.heroes.shift_remove(&id) {
            ctx.end_duel_from_hero(&mut hero, false);
            ctx.cancel_hero(&mut hero);
            hero.unit.clear_effects();
            hero.unit.max = hero.unit.original;
            ctx.heroes.insert(hero.id, hero);
        }
    });
}

fn slow(unit: &Unit) -> i32 {
    50 * unit.count("wall_slow")
        + 20 * unit.count("impale_slow")
        + 10 * unit.count("chilled")
        + 18 * unit.count("trident_slow")
        + 6 * unit.count("spear_slow")
}

fn hits(id: &str) -> i32 {
    if id == "impale" || id == "auto_attack_trident" {
        3
    } else {
        1
    }
}

impl Ctx<'_> {
    pub fn now(&self) -> i64 {
        self.battle.now
    }

    fn event(&mut self, kind: &str, from: i64, to: i64, key: &str, amount: i64) {
        self.battle
            .events
            .push(combat_event(kind, from, to, key, amount));
    }

    fn pos(&self, hero_id: i64) -> Option<Point> {
        self.world
            .snapshot(hero_id)
            .map(|snapshot| snapshot.position)
    }

    fn anchor(&self, hero: &Hero) -> Option<Point> {
        self.world.anchor(hero.id)
    }

    fn open_pvp(&self) -> bool {
        self.battle.region == "graveyard" || self.battle.region == "arena"
    }

    fn hostile(&self, a: &Hero, b: &Hero) -> bool {
        if a.id == b.id {
            return false;
        }
        if a.active() || b.active() {
            return a.active() && b.active() && a.opponent == b.id && b.opponent == a.id;
        }
        self.open_pvp() && (a.party.is_none() || a.party != b.party)
    }

    fn mob_anchor_point(&self, point: Point) -> Point {
        let Some(map) = self.world.map(&self.battle.region) else {
            return point;
        };
        let nearest = map.nearest(point, 750, 500);
        if nearest < 0 {
            point
        } else {
            map.point(nearest)
        }
    }

    fn mob_anchor(&self, mob: &Mob) -> Point {
        mob.point
            .map_or_else(|| Point::new(0, 0, 0), |point| self.mob_anchor_point(point))
    }

    fn in_range_point(
        &self,
        hero: &Hero,
        point: Point,
        radius: f64,
        target_hero: bool,
        target_id: i64,
        range: f64,
    ) -> bool {
        let Some(hero_point) = self.pos(hero.id) else {
            return false;
        };
        if distance(hero_point, point) > range + radius {
            return false;
        }
        let Some(hero_anchor) = self.anchor(hero) else {
            return false;
        };
        let target_anchor = if target_hero {
            self.world.anchor(target_id)
        } else {
            Some(self.mob_anchor_point(point))
        };
        let Some(target_anchor) = target_anchor else {
            return false;
        };
        self.world
            .clear(&self.battle.region, hero_anchor, target_anchor)
    }

    fn inspectable(&self, hero: &Hero, id: i64) -> bool {
        let Some(target_id) = (-id).checked_abs() else {
            return false;
        };
        if id < 0 {
            if target_id == hero.id {
                return false;
            }
            let Some(target) = self.heroes.get(&target_id) else {
                return false;
            };
            if target.unit.hp <= 0 || target.unit.count("stealth") > 0 {
                return false;
            }
            let (Some(a), Some(b)) = (self.pos(hero.id), self.pos(target_id)) else {
                return false;
            };
            distance(a, b) <= 30.0
        } else {
            let Some(target) = self.battle.mobs.get(&id) else {
                return false;
            };
            let (Some(point), Some(hero_point)) = (target.point, self.pos(hero.id)) else {
                return false;
            };
            target.unit.hp > 0
                && target.unit.count("stealth") == 0
                && distance(hero_point, point) <= 30.0
        }
    }

    fn victim(&self, hero: &Hero, id: i64) -> Option<Victim> {
        if id < 0 {
            let target = self.heroes.get(&-id)?;
            if self.hostile(hero, target) {
                Some(Victim::Hero(-id))
            } else {
                None
            }
        } else if self.battle.mobs.contains_key(&id) {
            Some(Victim::Mob(id))
        } else {
            None
        }
    }

    fn located(&self, victim: Victim) -> Option<(Point, f64, bool, i64)> {
        match victim {
            Victim::Hero(id) => {
                let hero = self.heroes.get(&id)?;
                Some((self.pos(id)?, hero.unit.radius, true, id))
            }
            Victim::Mob(id) => {
                let mob = self.battle.mobs.get(&id)?;
                Some((mob.point?, mob.unit.radius, false, id))
            }
        }
    }

    fn in_range_victim(&self, hero: &Hero, victim: Victim, range: f64) -> bool {
        let Some((point, radius, is_hero, id)) = self.located(victim) else {
            return false;
        };
        if !is_hero {
            let alive = self
                .battle
                .mobs
                .get(&id)
                .is_some_and(|mob| mob.unit.hp > 0 && mob.unit.count("stealth") == 0);
            if !alive {
                return false;
            }
        }
        self.in_range_point(hero, point, radius, is_hero, id, range)
    }

    fn ability(&self, key: &str) -> Option<&Ability> {
        self.monsters.ability(key)
    }

    fn duration(&self, key: &str) -> i64 {
        self.ability(key)
            .map_or(0, |ability| ability.duration_ms() as i64 / 10)
    }

    #[allow(clippy::too_many_arguments)] // Java's Battle.apply signature; grouping these would hide the parameter order.
    fn apply(
        &mut self,
        target: &mut Actor<'_>,
        key: &str,
        tier: i32,
        count: i32,
        cap: i32,
        source: i64,
        mut duration: i64,
    ) {
        let black_dragon = target
            .mob()
            .is_some_and(|mob| mob.species == "black_dragon");
        if black_dragon && (key.ends_with("_stun") || key == "silenced" || key == "nature_root") {
            return;
        }
        if (key.ends_with("_stun") || key == "nature_root")
            && let Some(hero) = target.hero_mut()
        {
            if hero.unit.count("interrupt_guard") > 0 {
                return;
            }
            if hero.unit.take("iron_will_cc_guard") > 0 {
                let base = if duration > 0 {
                    duration
                } else {
                    self.duration(key)
                };
                duration = (base / 2).max(1);
            }
            self.world.stop(hero.id, self.battle.now);
            if key.ends_with("_stun") {
                self.interrupt_hero(hero);
            }
        }
        let now = self.battle.now;
        let unit = target.unit_mut();
        let effect = if per_source(key) {
            let marker = SourceEffect {
                key: key.to_string(),
                source,
            };
            let expired = unit
                .sourced
                .get(&marker)
                .is_some_and(|effect| effect.end <= now);
            if unit.sourced.get(&marker).is_none() || expired {
                unit.sourced.insert(marker.clone(), Effect::default());
            }
            unit.sourced.get_mut(&marker).expect("inserted effect")
        } else {
            unit.effects.entry(key.to_string()).or_default()
        };
        if effect.order == 0 {
            unit.effect_sequence += 1;
            effect.order = unit.effect_sequence;
        }
        effect.count = cap.min(count + effect.count);
        effect.source = source;
        effect.tier = tier;
        let duration = if duration > 0 {
            duration
        } else {
            self.duration(key)
        };
        effect.end = now + duration;
        if key == "poison_stack" {
            effect.end = (if effect.next == 0 {
                now + 100
            } else {
                effect.next
            }) + (effect.count as i64 - 1) * 100;
        }
        if effect.end == now {
            effect.end = 0;
        }
        if effect.next == 0 {
            effect.next = now + period(key);
        }
    }

    fn buff(&mut self, target: &mut Actor<'_>, key: &str, tier: i32, count: i32, cap: i32) {
        let source = target.source_id();
        self.apply(target, key, tier, count, cap, source, 0);
    }

    fn debuff(
        &mut self,
        source: &Actor<'_>,
        target: &mut Actor<'_>,
        key: &str,
        tier: i32,
        count: i32,
        cap: i32,
    ) {
        let source_id = source.source_id();
        self.apply(target, key, tier, count, cap, source_id, 0);
    }

    fn cancel_hero(&mut self, hero: &mut Hero) {
        if let Some(cast) = hero.cast.take() {
            self.event("cancel", hero.id, 0, &cast.key, 0);
        }
        hero.pending_skill = 0;
        hero.inspected = 0;
        hero.target = 0;
        let owner = self.world.snapshot(hero.id).map(|snapshot| snapshot.owner);
        if owner == Some(crate::game::models::movement::MovementOwner::CombatChase) {
            self.world.stop(hero.id, self.battle.now);
        }
    }

    fn interrupt_hero(&mut self, hero: &mut Hero) {
        let Some(cast) = hero.cast.clone() else {
            return;
        };
        if hero.unit.count("interrupt_guard") > 0 {
            return;
        }
        let now = self.battle.now;
        if hero.executing(now) {
            if !hero.committed {
                self.commit_hero(hero, &cast, hero.execution_at);
            }
        } else if let Some(item) = hero.worn.get(SLOTS[cast.slot]) {
            let end = now + hero.cooldown_ticks(5000);
            hero.cooldowns
                .entry(item.uid)
                .and_modify(|current| *current = (*current).max(end))
                .or_insert(end);
        }
        self.event("interrupted", hero.id, 0, &cast.key, 0);
        hero.message = "Interrupted".to_string();
        self.event("cancel", hero.id, 0, &cast.key, 0);
        hero.cast = None;
    }

    fn commit_hero(&mut self, hero: &mut Hero, action: &Cast, tick: i64) {
        if action.slot != 0 {
            let cooldown = self
                .ability(&action.key)
                .map_or(0, |ability| ability.cooldown_ms());
            let end = tick + hero.cooldown_ticks(cooldown);
            if let Some(item) = hero.worn.get(SLOTS[action.slot]) {
                hero.cooldowns.insert(item.uid, end);
            }
        }
        hero.gcd = tick + 1.max(hero.cooldown_ticks(500));
    }

    pub fn move_hero(&mut self, hero_id: i64, goal: WorldPosition, tick: i64) -> bool {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return false;
        };
        self.battle.now = tick;
        if hero.unit.hp <= 0 || hero.rooted() || hero.executing(tick) {
            self.put_hero(hero);
            return false;
        }
        let start = self.pos(hero.id);
        if self.world.move_to(hero.id, goal, tick) != WorldResult::Accepted {
            self.put_hero(hero);
            return false;
        }
        if self
            .world
            .snapshot(hero.id)
            .is_some_and(|snapshot| snapshot.moving)
            && let Some(start) = start
        {
            hero.dx = goal.x - start.x;
            hero.dz = goal.y - start.y;
            hero.has_heading = hero.dx != 0 || hero.dz != 0;
            hero.heading_tick = tick;
        }
        let target = hero.target;
        let inspected = hero.inspected;
        self.cancel_hero(&mut hero);
        hero.inspected = inspected;
        hero.target = target;
        hero.manual = true;
        self.put_hero(hero);
        true
    }

    pub fn select(&mut self, hero_id: i64, id: i64) {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return;
        };
        let now = self.battle.now;
        if hero.unit.hp <= 0 {
            self.put_hero(hero);
            return;
        }
        let owner = self.world.snapshot(hero.id).map(|snapshot| snapshot.owner);
        if hero.executing(now)
            || owner == Some(crate::game::models::movement::MovementOwner::Forced)
        {
            self.put_hero(hero);
            return;
        }
        if id == 0 {
            self.cancel_hero(&mut hero);
            self.put_hero(hero);
            return;
        }
        if id < 0
            && self.inspectable(&hero, id)
            && let Some(target) = self.heroes.get(&-id)
            && !self.hostile(&hero, target)
        {
            hero.message = if hero.party.is_some() && hero.party == target.party {
                "Party member".to_string()
            } else if self.open_pvp() || hero.active() {
                "Player unavailable during a duel".to_string()
            } else {
                "Safe zone: press J to challenge this player".to_string()
            };
            self.put_hero(hero);
            return;
        }
        let Some(victim) = self.victim(&hero, id) else {
            hero.message = "Target unavailable".to_string();
            self.put_hero(hero);
            return;
        };
        let Some((point, _, is_hero, target_id)) = self.located(victim) else {
            hero.message = "Target unavailable".to_string();
            self.put_hero(hero);
            return;
        };
        let Some(hero_point) = self.pos(hero.id) else {
            self.put_hero(hero);
            return;
        };
        let (target_hp, target_stealth) = match victim {
            Victim::Hero(id) => {
                let target = self.heroes.get(&id).expect("victim");
                (target.unit.hp, target.unit.count("stealth"))
            }
            Victim::Mob(id) => {
                let target = self.battle.mobs.get(&id).expect("victim");
                (target.unit.hp, target.unit.count("stealth"))
            }
        };
        if target_hp <= 0 || target_stealth > 0 || distance(hero_point, point) > 30.0 {
            hero.message = "Target unavailable".to_string();
            self.put_hero(hero);
            return;
        }
        if (hero.target == id && !hero.manual && hero.pending_skill == 0)
            || hero.controlled()
            || hero.cast.is_some()
        {
            self.put_hero(hero);
            return;
        }
        self.cancel_hero(&mut hero);
        self.world.stop(hero.id, now);
        hero.unit.take("stealth");
        hero.target = id;
        hero.manual = false;
        hero.route = 0;
        let _ = (is_hero, target_id);
        self.put_hero(hero);
    }

    fn put_hero(&mut self, hero: Hero) {
        let id = hero.id;
        self.heroes.insert(id, hero);
    }

    fn temporary_hero(&mut self, id: i64, f: impl FnOnce(&mut Ctx<'_>, &mut Hero)) {
        let Some(mut hero) = self.heroes.shift_remove(&id) else {
            return;
        };
        f(self, &mut hero);
        self.put_hero(hero);
    }

    pub fn inspect(&mut self, hero_id: i64, id: i64) {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return;
        };
        let now = self.battle.now;
        if hero.unit.hp <= 0 || hero.executing(now) {
            self.put_hero(hero);
            return;
        }
        if id != 0 && !self.inspectable(&hero, id) {
            hero.message = "Target unavailable".to_string();
            self.put_hero(hero);
            return;
        }
        self.cancel_hero(&mut hero);
        hero.inspected = id;
        self.put_hero(hero);
    }

    pub fn challenge(&mut self, hero_id: i64, id: i64) {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return;
        };
        let now = self.battle.now;
        let valid = hero.unit.hp > 0
            && !hero.controlled()
            && hero.opponent == 0
            && id != hero.id
            && self
                .heroes
                .get(&id)
                .is_some_and(|opponent| opponent.unit.hp > 0 && opponent.opponent == 0);
        if !valid {
            hero.message = "Duel unavailable".to_string();
            self.put_hero(hero);
            return;
        }
        hero.opponent = id;
        hero.expires = now + 1500;
        hero.message = "Duel invitation sent".to_string();
        if let Some(opponent) = self.heroes.get_mut(&id) {
            opponent.opponent = hero.id;
            opponent.invited = true;
            opponent.expires = now + 1500;
        }
        self.put_hero(hero);
    }

    pub fn answer(&mut self, hero_id: i64, id: i64, yes: bool) {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return;
        };
        if id != hero.opponent || !hero.invited || hero.active() {
            self.put_hero(hero);
            return;
        }
        let now = self.battle.now;
        let Some(mut other) = self.heroes.shift_remove(&id) else {
            self.end_duel_from_hero(&mut hero, false);
            self.put_hero(hero);
            return;
        };
        if !yes || now >= hero.expires || other.unit.hp <= 0 || hero.unit.hp <= 0 {
            self.end_duel_between(&mut hero, &mut other, false);
            if yes {
                other.message = "Duel unavailable".to_string();
            } else {
                other.message = "Duel invitation declined".to_string();
            }
            self.put_hero(hero);
            self.put_hero(other);
            return;
        }
        hero.invited = false;
        self.cancel_hero(&mut hero);
        hero.duel_start = self.pos(hero.id);
        hero.message = "Duel started".to_string();
        self.cancel_hero(&mut other);
        other.duel_start = self.pos(other.id);
        other.message = "Duel started".to_string();
        let hero_opponent = hero.opponent;
        let other_opponent = other.opponent;
        for (player, opponent) in [(&mut hero, hero_opponent), (&mut other, other_opponent)] {
            self.cancel_hero(player);
            self.world.stop(player.id, now);
            player.unit.take("stealth");
            player.target = -opponent;
            player.manual = false;
            player.route = 0;
        }
        self.put_hero(hero);
        self.put_hero(other);
    }

    pub fn use_on(&mut self, hero_id: i64, slot: usize, intended: i64) -> bool {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return false;
        };
        let valid = intended != 0
            && intended
                == if hero.inspected != 0 {
                    hero.inspected
                } else {
                    hero.target
                };
        if !valid {
            hero.message = "Target changed. Select again.".to_string();
            self.put_hero(hero);
            return false;
        }
        let used = self.use_hero(&mut hero, slot);
        self.put_hero(hero);
        used
    }

    pub fn use_skill(&mut self, hero_id: i64, slot: usize) -> bool {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return false;
        };
        let used = self.use_hero(&mut hero, slot);
        self.put_hero(hero);
        used
    }

    fn use_hero(&mut self, hero: &mut Hero, slot: usize) -> bool {
        let now = self.battle.now;
        if slot >= SLOTS.len() || hero.unit.hp <= 0 || hero.controlled() {
            return false;
        }
        if self.world.snapshot(hero.id).is_some_and(|snapshot| {
            snapshot.owner == crate::game::models::movement::MovementOwner::Forced
        }) {
            return false;
        }
        if slot > 0 && hero.unit.count("silenced") > 0 {
            hero.message = "Silenced".to_string();
            return false;
        }
        if hero.executing(now) {
            hero.message = "Action in progress".to_string();
            return false;
        }
        let key = hero.action(slot, self.items);
        let Some(row) = self.ability(&key).cloned() else {
            hero.message = "Equip gear first".to_string();
            return false;
        };
        let basic = slot == 0;
        if now < hero.gcd
            || (!basic
                && hero
                    .worn
                    .get(SLOTS[slot])
                    .is_some_and(|item| hero.cooldowns.get(&item.uid).copied().unwrap_or(0) > now))
        {
            if !basic {
                hero.message = "Ability is not ready".to_string();
            }
            return false;
        }
        if basic && now < hero.unit.next_attack {
            return false;
        }
        let windup = hero.adjusted(row.cast_time_ms());
        let execution = hero.adjusted(row.execution_time_ms());
        if hero.cast.is_some() && (basic || windup + execution > 0) {
            return false;
        }
        let base = base_key(&key);
        if hero.rooted()
            && matches!(
                base.as_str(),
                "shoes_blink" | "lboots_dash" | "kite_guarded_advance" | "waraxe_blood_rush"
            )
        {
            hero.message = "Rooted".to_string();
            return false;
        }
        let targeted = row.trigger_range() > 0;
        let inspecting = targeted && hero.inspected != 0;
        let target = if inspecting {
            hero.inspected
        } else {
            hero.target
        };
        let victim = self.victim(hero, target);
        if inspecting && (victim.is_none() || !self.inspectable(hero, target)) {
            hero.message = "Target cannot be attacked".to_string();
            return false;
        }
        let range = row.trigger_range() as f64;
        if targeted && victim.is_none_or(|victim| !self.in_range_victim(hero, victim, range)) {
            let chase = !basic
                && !hero.rooted()
                && victim.is_some_and(|victim| {
                    let Some((point, _, is_hero, target_id)) = self.located(victim) else {
                        return false;
                    };
                    let Some(hero_point) = self.pos(hero.id) else {
                        return false;
                    };
                    distance(hero_point, point) <= 30.0
                        && self.chase_target(hero, victim, is_hero, target_id)
                });
            if chase {
                hero.target = target;
                hero.inspected = 0;
                hero.pending_skill = slot;
                hero.manual = false;
                hero.route = now + 40;
                return true;
            } else if !basic {
                hero.message = "Select a target in clear range".to_string();
            }
            return false;
        }
        if inspecting {
            hero.target = target;
            hero.inspected = 0;
            hero.manual = false;
        }
        hero.pending_skill = 0;
        self.world.stop(hero.id, now);
        hero.unit.take("stealth");
        let duration = windup + execution;
        let action = Cast {
            slot,
            key: key.clone(),
            victim: if targeted { hero.target } else { 0 },
            start: now,
            end: now + duration,
        };
        if basic {
            hero.unit.next_attack = now + hero.adjusted(1500);
        }
        if windup == 0 {
            self.commit_hero(hero, &action, now);
        }
        self.event("cast", hero.id, action.victim, &key, duration);
        if duration == 0 {
            self.resolve_hero(hero, &action);
        } else {
            hero.execution_at = now + windup;
            hero.committed = windup == 0;
            hero.cast = Some(action);
        }
        true
    }

    fn chase_target(
        &mut self,
        hero: &Hero,
        _victim: Victim,
        is_hero: bool,
        target_id: i64,
    ) -> bool {
        let anchor = if is_hero {
            self.world.anchor(target_id)
        } else {
            self.battle
                .mobs
                .get(&target_id)
                .map(|mob| self.mob_anchor(mob))
        };
        let Some(anchor) = anchor else {
            return false;
        };
        self.world.chase(hero.id, anchor, self.battle.now)
    }

    fn resolve_hero(&mut self, hero: &mut Hero, cast: &Cast) {
        let victim = if cast.victim < 0 {
            self.heroes.get(&-cast.victim).and_then(|target| {
                self.hostile(hero, target)
                    .then_some(Victim::Hero(-cast.victim))
            })
        } else if self.battle.mobs.contains_key(&cast.victim) {
            Some(Victim::Mob(cast.victim))
        } else {
            None
        };
        let Some(row) = self.ability(&cast.key).cloned() else {
            self.event("cancel", hero.id, 0, &cast.key, 0);
            return;
        };
        let range = row.resolve_range() as f64;
        let action_matches = hero.action(cast.slot, self.items) == cast.key;
        let range_matches = row.trigger_range() <= 0
            || victim.is_some_and(|victim| {
                self.in_range_victim(hero, victim, if range > 0.0 { range } else { 10.0 })
            });
        if !action_matches || !range_matches {
            self.event("cancel", hero.id, 0, &cast.key, 0);
            return;
        }
        let tier = key_tier(&cast.key);
        let id = base_key(&cast.key);
        if id == "kite_guarded_advance" || id == "waraxe_blood_rush" {
            if id == "waraxe_blood_rush" {
                self.dash(hero, None, 10.0);
                let some_victim = victim;
                if !some_victim.is_some_and(|victim| self.in_range_victim(hero, victim, 2.0)) {
                    self.event("cancel", hero.id, 0, &cast.key, 0);
                    hero.message = "Charge blocked".to_string();
                    return;
                }
            } else {
                self.dash(hero, None, 3.0);
            }
        }
        if cast.slot == 1 {
            self.weapon_passive(hero);
        }
        self.event("resolve", hero.id, cast.victim, &cast.key, 0);
        if cast.victim != 0 && id != "kite_guarded_advance" {
            self.strike_hero(hero, cast.victim, cast, &row);
        } else {
            self.self_skill(hero, &id, tier);
        }
        if cast.slot != 0 {
            hero.unit.consume_disrupt();
        }
    }

    fn weapon_passive(&mut self, hero: &mut Hero) {
        let Some(item) = hero.worn.get("neck").cloned() else {
            return;
        };
        match item.key.as_str() {
            "sunward_amulet" => {
                let amount = hero.magic() * (10 + 5 * item.tier) / 100;
                hero.unit.heal(amount);
            }
            "veilstitch_amulet" | "verdant_amulet" => {
                let family = item.key.split('_').next().unwrap_or("");
                let key = format!("{family}_skill_speed_t{}", item.tier);
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    &key,
                    item.tier,
                    item.tier + 2,
                    item.tier + 2,
                );
            }
            "nullstone_amulet" => {
                if !self.purge_one(hero) {
                    return;
                }
            }
            _ => return,
        }
        self.event("accessory", hero.id, 0, &item.key, item.tier as i64);
    }

    fn purge_one(&mut self, hero: &mut Hero) -> bool {
        let mut first: Option<(u64, &'static str, bool)> = None;
        for (key, effect) in &hero.unit.effects {
            if !SOFT_DEBUFFS.contains(&key.as_str()) && key != "lunge_recovery" {
                continue;
            }
            if first.is_none_or(|(order, _, _)| effect.order < order) {
                first = Some((effect.order, "effects", false));
            }
        }
        for effect in hero.unit.sourced.values() {
            if first.is_none_or(|(order, _, _)| effect.order < order) {
                first = Some((effect.order, "sourced", false));
            }
        }
        for effect in hero.unit.disruption.values() {
            if first.is_none_or(|(order, _, _)| effect.order < order) {
                first = Some((effect.order, "disruption", false));
            }
        }
        let Some((order, _, _)) = first else {
            return false;
        };
        let mut removed_sourced = false;
        if hero
            .unit
            .sourced
            .values()
            .any(|effect| effect.order == order)
        {
            hero.unit.sourced.retain(|_, effect| effect.order != order);
            removed_sourced = true;
        } else if hero
            .unit
            .effects
            .values()
            .any(|effect| effect.order == order)
        {
            hero.unit.effects.retain(|_, effect| effect.order != order);
        } else {
            hero.unit
                .disruption
                .retain(|_, effect| effect.order != order);
        }
        if removed_sourced {
            hero.unit.update_maximum();
        }
        true
    }

    fn dash(&mut self, hero: &mut Hero, target: Option<&Actor<'_>>, mut metres: f64) {
        if hero.rooted() {
            return;
        }
        let Some(point) = self.pos(hero.id) else {
            return;
        };
        let mut dx = hero.dx as f64;
        let mut dz = hero.dz as f64;
        if let Some(target) = target {
            let target_point = if let Some(hero) = target.hero() {
                self.pos(hero.id)
            } else {
                target.mob().and_then(|mob| mob.point)
            };
            if let Some(target_point) = target_point {
                dx = (target_point.x - point.x) as f64;
                dz = (target_point.y - point.y) as f64;
                metres = metres.min((dx.hypot(dz) / 1000.0 - 1.4).max(0.0));
            }
        }
        let norm = dx.hypot(dz);
        if norm == 0.0 || metres < 0.5 {
            return;
        }
        let Some(map) = self.world.map(&self.battle.region) else {
            return;
        };
        let goal = Point::new(
            point.x + (dx * metres * 1000.0 / norm) as i32,
            point.y + (dz * metres * 1000.0 / norm) as i32,
            point.height,
        );
        let destination = map.nearest(goal, 500, 700);
        if destination < 0 {
            return;
        }
        let destination = map.point(destination);
        if let Some(anchor) = self.anchor(hero)
            && self.world.clear(&self.battle.region, anchor, destination)
        {
            self.world.relocate(hero.id, destination);
        }
    }

    fn self_skill(&mut self, hero: &mut Hero, id: &str, tier: i32) {
        let n = STACKS.get(tier as usize).copied().unwrap_or(0);
        match id {
            "round_bash" => self.buff(&mut Actor::Hero(&mut *hero), "timed_block", tier, 1, 1),
            "tower_wall" => {
                self.buff(&mut Actor::Hero(&mut *hero), "tower_wall", tier, 1, 1);
                let defense = self.defense(hero);
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "tower_bubble",
                    tier,
                    40 + 2 * defense,
                    1000,
                );
                self.buff(&mut Actor::Hero(&mut *hero), "wall_slow", tier, 1, 1);
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "displacement_immune",
                    tier,
                    1,
                    1,
                );
            }
            "kite_guarded_advance" => {
                self.buff(&mut Actor::Hero(&mut *hero), "kite_guard", tier, tier, 6)
            }
            "chood_focus" => {
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "focus_attack_power",
                    tier,
                    n,
                    8,
                );
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "focus_skill_power",
                    tier,
                    n,
                    8,
                );
            }
            "lhelmet_hunters_speed" => {
                self.buff(&mut Actor::Hero(&mut *hero), "hunters_speed", tier, n, 8)
            }
            "coif_cleanse" => {
                hero.unit.sourced.clear();
                hero.unit.disruption.clear();
                hero.unit
                    .effects
                    .retain(|key, _| !SOFT_DEBUFFS.contains(&key.as_str()));
                hero.unit.update_maximum();
            }
            "phelmet_iron_will" => {
                self.buff(&mut Actor::Hero(&mut *hero), "iron_will", tier, n, 8);
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "iron_will_cc_guard",
                    tier,
                    1,
                    1,
                );
            }
            "robe_time_skip" => {
                for slot in SLOTS {
                    if slot != "chest"
                        && let Some(item) = hero.worn.get(slot)
                    {
                        hero.cooldowns.remove(&item.uid);
                    }
                }
            }
            "tunic_vanish" => {
                self.cancel_hero(hero);
                self.buff(&mut Actor::Hero(&mut *hero), "stealth", tier, 1, 1);
            }
            "mail_hauberk_revenge" => {
                self.buff(&mut Actor::Hero(&mut *hero), "revenge_stack", tier, n, 50)
            }
            "plate_chestplate_guardian" => {
                let defense = self.defense(hero);
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "guardian_shield",
                    tier,
                    20 + 5 * tier + defense * (12 + 3 * tier) / 10,
                    1000,
                );
                self.buff(&mut Actor::Hero(&mut *hero), "interrupt_guard", tier, 1, 1);
            }
            "pants_haste" => {
                self.buff(&mut Actor::Hero(&mut *hero), "touch_of_nature", tier, n, 50);
                self.buff(&mut Actor::Hero(&mut *hero), "cooldown_focus", tier, n, 8);
            }
            "life_charge" => self.buff(&mut Actor::Hero(&mut *hero), "lifesteal", tier, n, 8),
            "leggings_kick" => {
                hero.unit.heal(20 + 10 * tier);
                self.buff(
                    &mut Actor::Hero(&mut *hero),
                    "patch_up_shield",
                    tier,
                    20 + 10 * tier,
                    1000,
                );
            }
            "pleggings_brace" => self.buff(
                &mut Actor::Hero(&mut *hero),
                "bulwark_shield",
                tier,
                56 + 24 * tier,
                1000,
            ),
            "shoes_blink" => {
                self.dash(hero, None, 4.0);
                self.buff(&mut Actor::Hero(&mut *hero), "blink_focus", tier, 1, 1);
            }
            "lboots_dash" => self.dash(hero, None, 3.0),
            "mboots_run_away" => self.buff(&mut Actor::Hero(&mut *hero), "run_away", tier, 1, 1),
            "pboots_charge" => self.buff(&mut Actor::Hero(&mut *hero), "ramp_run", tier, 1, 12),
            _ => {}
        }
    }

    fn shielded(target: &Actor<'_>) -> bool {
        SHIELDS.iter().any(|key| target.unit().count(key) > 0)
    }

    fn defense(&self, hero: &Hero) -> i32 {
        let mut armor = (hero.stat("defense") as f64
            * (1.0 + 0.01 * hero.stat("defense_percent") as f64))
            .round() as i32;
        armor += 6 * hero.unit.count("kite_guard") + 30 * hero.unit.count("tower_wall");
        armor = (armor
            - 3 * hero.unit.count("guard_cut")
            - 10 * hero.unit.count("torn_guard")
            - 15 * hero.unit.count("shattered_defense"))
        .max(0);
        armor * (100 + 5 * hero.unit.count("iron_will")) / 100
    }

    fn strike_hero(&mut self, hero: &mut Hero, victim_id: i64, cast: &Cast, row: &Ability) {
        if victim_id < 0 {
            let Some(mut target) = self.heroes.shift_remove(&-victim_id) else {
                self.event("cancel", hero.id, 0, &cast.key, 0);
                return;
            };
            {
                let mut source = Actor::Hero(&mut *hero);
                let mut target_actor = Actor::Hero(&mut target);
                self.strike_actors(&mut source, &mut target_actor, cast, row);
            }
            self.heroes.insert(target.id, target);
        } else if let Some(mut target) = self.battle.mobs.shift_remove(&victim_id) {
            {
                let mut source = Actor::Hero(&mut *hero);
                let mut target_actor = Actor::Mob(&mut target);
                self.strike_actors(&mut source, &mut target_actor, cast, row);
            }
            self.battle.mobs.insert(target.id, target);
        } else {
            self.event("cancel", hero.id, 0, &cast.key, 0);
        }
    }

    fn strike_actors(
        &mut self,
        source: &mut Actor<'_>,
        target: &mut Actor<'_>,
        cast: &Cast,
        row: &Ability,
    ) {
        let tier = key_tier(&cast.key);
        let basic = cast.slot == 0;
        let id = base_key(&cast.key);
        let (attack, magic) = {
            let Some(hero) = source.hero() else {
                return;
            };
            (hero.attack_power(), hero.magic())
        };
        let power = row.base_power() as f64
            + attack as f64 * row.attack_power_multiplier()
            + magic as f64 * row.skill_power_multiplier();
        let fraction = target.unit().hp as f64 / target.unit().max.max(1) as f64;
        let shielded = id == "shatter" && Self::shielded(target);
        let amount = self.weapon_power(source, target, &id, tier, basic, power);
        if amount == 0 {
            return;
        }
        let raw = amount;
        let mut bonus_percent = 0;
        if let Some(counter) = source.unit_mut().effects.remove("counter_strike") {
            bonus_percent = 180 + 20 * counter.tier;
        }
        let mut blink = false;
        if !basic && let Some(hero) = source.hero_mut() {
            blink = hero.unit.take("blink_focus") > 0;
        }
        if blink {
            bonus_percent += 20;
        }
        let duel = source.hero().is_some_and(Hero::active);
        for index in 0..hits(&id) {
            if target.unit().hp <= 0 {
                break;
            }
            let amount = if index == 0 {
                raw * (100 + bonus_percent) / 100
            } else {
                raw
            };
            if target.mob().is_some() {
                let (mob_id, defense) = {
                    let target_mob = target.mob().expect("mob");
                    (
                        target_mob.id,
                        (target_mob.defense
                            - 3 * target_mob.unit.count("guard_cut")
                            - 10 * target_mob.unit.count("torn_guard")
                            - 15 * target_mob.unit.count("shattered_defense"))
                        .max(0),
                    )
                };
                let damage = if id == "lunge" {
                    amount
                } else {
                    (amount * 100 / (100 + defense)).max(1)
                };
                let Some(hero) = source.hero_mut() else {
                    return;
                };
                let Some(mob) = target.mob_mut() else {
                    return;
                };
                self.hit_mob(hero, mob, damage, true, true);
                let _ = mob_id;
            } else if let (Some(source_hero), Some(target_hero)) =
                (source.hero_mut(), target.hero_mut())
            {
                self.duel_hit_heroes(source_hero, target_hero, amount, id == "lunge", true);
            }
            if duel && !source.hero().is_some_and(Hero::active) {
                return;
            }
        }
        let percent = if basic {
            source
                .hero()
                .map_or(0, |hero| hero.neck("stormglass_amulet"))
        } else {
            0
        };
        if percent > 0 && target.unit().hp > 0 {
            let bonus = (raw * percent + 99) / 100;
            let (from, to, tier_value) = (
                source.id(),
                target.id(),
                source
                    .hero()
                    .and_then(|hero| hero.worn.get("neck"))
                    .map_or(0, |item| item.tier),
            );
            self.event(
                "accessory",
                from,
                to,
                "stormglass_amulet",
                tier_value as i64,
            );
            if target.mob().is_some() {
                let Some(hero) = source.hero_mut() else {
                    return;
                };
                let Some(mob) = target.mob_mut() else {
                    return;
                };
                self.hit_mob(hero, mob, bonus, true, false);
            } else if let (Some(source_hero), Some(target_hero)) =
                (source.hero_mut(), target.hero_mut())
            {
                self.duel_hit_heroes(source_hero, target_hero, bonus, true, false);
            }
            if duel && !source.hero().is_some_and(Hero::active) {
                return;
            }
        }
        let should_after = !shielded
            && target.unit().hp > 0
            && (target.mob().is_some()
                || source
                    .hero()
                    .zip(target.hero())
                    .is_some_and(|(source, target)| self.hostile(source, target)));
        if should_after {
            self.after_hit(source, target, &id, tier, fraction);
        }
    }

    fn hit_mob(&mut self, hero: &mut Hero, mob: &mut Mob, damage: i32, direct: bool, leech: bool) {
        if mob.unit.hp <= 0 {
            return;
        }
        let now = self.battle.now;
        hero.engage(mob.id, true, now);
        let dealt = mob.unit.hp.min(damage);
        mob.unit.hp -= dealt;
        if leech {
            hero.unit
                .heal(dealt * 5 * hero.unit.count("lifesteal") / 100);
        }
        self.event("hit", hero.id, mob.id, "", dealt as i64);
        if mob.unit.hp != 0 {
            return;
        }
        self.event("death", hero.id, mob.id, &mob.species, 0);
        let member_ids = self.members.clone();
        for member in member_ids {
            if member == hero.id {
                if hero.target == mob.id {
                    self.cancel_hero(hero);
                    hero.disengage();
                }
            } else {
                let targets = self
                    .heroes
                    .get(&member)
                    .is_some_and(|other| other.target == mob.id);
                if targets {
                    self.temporary_hero(member, |ctx, other| ctx.cancel_hero(other));
                }
            }
        }
        let anchor = self.mob_anchor(mob);
        self.battle.signals.push(BattleSignal::MonsterDefeated {
            hero: hero.id,
            species: mob.species.clone(),
            point: mob.point.unwrap_or_else(|| Point::new(0, 0, 0)),
            anchor,
        });
        hero.loot = true;
        let _ = direct;
    }

    fn duel_hit_heroes(
        &mut self,
        source: &mut Hero,
        target: &mut Hero,
        damage: i32,
        piercing: bool,
        leech: bool,
    ) {
        if !self.hostile(source, target) || target.unit.hp <= 0 {
            return;
        }
        let now = self.battle.now;
        source.engage(-target.id, true, now);
        target.engage(-source.id, false, now);
        let loss = if leech {
            self.mitigate(target, damage, -source.id, piercing)
        } else {
            target.unit.hp.min(damage)
        };
        if !leech {
            self.revenge_on_damage(target, loss);
        }
        target.unit.hp -= loss;
        target.rest = now + 500;
        if leech {
            source
                .unit
                .heal(loss * 5 * source.unit.count("lifesteal") / 100);
        }
        self.event("duel_hit", source.id, target.id, "", loss as i64);
        if target.unit.hp == 0 {
            if target.active() {
                self.end_duel_between(target, source, true);
            } else {
                if source.target == -target.id {
                    source.disengage();
                }
                self.down(target, 0);
            }
        }
    }

    fn revenge_on_damage(&mut self, hero: &mut Hero, loss: i32) {
        let Some(revenge) = hero.unit.effects.get("revenge_stack").cloned() else {
            return;
        };
        if loss > 0 && loss < hero.unit.hp {
            let tier = revenge.tier;
            let count = STACKS.get(tier as usize).copied().unwrap_or(0);
            self.buff(
                &mut Actor::Hero(&mut *hero),
                "revenge_stack",
                tier,
                count,
                50,
            );
        }
    }

    fn mitigate(&mut self, hero: &mut Hero, mut damage: i32, from: i64, piercing: bool) -> i32 {
        let armor = self.defense(hero);
        if let Some(block) = hero.unit.effects.remove("timed_block") {
            damage = damage * (38 - block.tier * 3) / 100;
            self.buff(
                &mut Actor::Hero(&mut *hero),
                "counter_strike",
                block.tier,
                1,
                1,
            );
            self.event("block", hero.id, from, "round_bash", block.tier as i64);
        }
        while !piercing && damage > 0 {
            let mut chosen: Option<(String, u64, i32, i32)> = None;
            for name in SHIELDS {
                if let Some(shield) = hero.unit.effects.get(name)
                    && shield.count > 0
                    && chosen
                        .as_ref()
                        .is_none_or(|(_, order, _, _)| shield.order < *order)
                {
                    chosen = Some((name.to_string(), shield.order, shield.count, shield.tier));
                }
            }
            let Some((name, _, count, tier)) = chosen else {
                break;
            };
            let absorbed = count.min(damage);
            damage -= absorbed;
            if let Some(shield) = hero.unit.effects.get_mut(&name) {
                shield.count -= absorbed;
                shield.absorbed += absorbed;
            }
            self.event("block", hero.id, from, &name, tier as i64);
        }
        let loss = hero.unit.hp.min(if damage == 0 || piercing {
            damage
        } else {
            (damage * 100 / (100 + armor)).max(1)
        });
        self.revenge_on_damage(hero, loss);
        loss
    }

    fn monster_damage(&mut self, monster_id: i64, hero: &mut Hero, loss: i32) {
        let now = self.battle.now;
        hero.engage(monster_id, false, now);
        hero.unit.hp -= loss;
        hero.rest = now + 500;
        self.event("hurt", monster_id, hero.id, "", loss as i64);
        if hero.unit.hp == 0 {
            self.down(hero, monster_id);
        }
    }

    fn down(&mut self, hero: &mut Hero, monster_id: i64) {
        let now = self.battle.now;
        hero.disengage();
        hero.unit.max = hero.unit.original;
        self.cancel_hero(hero);
        hero.unit.clear_effects();
        if hero.opponent != 0 {
            self.end_duel_from_hero(hero, false);
        }
        hero.revive = now + 300;
        self.world.stop(hero.id, now);
        let member_ids = self.members.clone();
        for member in member_ids {
            if member == hero.id {
                continue;
            }
            self.temporary_hero(member, |ctx, other| {
                if other.target == -hero.id {
                    ctx.cancel_hero(other);
                }
                if other.inspected == -hero.id {
                    other.inspected = 0;
                }
            });
        }
        self.event("down", monster_id, hero.id, "", 0);
    }

    fn incoming(&mut self, mob: &mut Mob, hero: &mut Hero, shares: i32) {
        let mut power = if mob.nova {
            (mob.nova_power / shares.max(1)).max(1)
        } else {
            mob.power
        };
        let mut id = String::new();
        let mut tier = 0;
        let fraction = hero.unit.hp as f64 / hero.unit.max.max(1) as f64;
        let mut shielded = false;
        if !mob.pending.is_empty() && !mob.nova {
            let Some(row) = self.ability(&mob.pending).cloned() else {
                return;
            };
            tier = key_tier(&mob.pending);
            id = base_key(&mob.pending);
            let basic = mob.pending == mob.basic;
            let raw = row.base_power() as f64
                + (mob.attack + 3 * mob.unit.count("confident_shot")) as f64
                    * row.attack_power_multiplier()
                + (mob.magic * (100 - 5 * mob.unit.disrupt_stacks()).max(0) / 100) as f64
                    * row.skill_power_multiplier();
            shielded = id == "shatter" && Self::shielded(&Actor::Hero(&mut *hero));
            {
                let mut source = Actor::Mob(&mut *mob);
                let mut target = Actor::Hero(&mut *hero);
                power = self.weapon_power(&mut source, &mut target, &id, tier, basic, raw);
            }
            if !basic {
                mob.unit.consume_disrupt();
            }
            if power == 0 {
                return;
            }
        }
        for _ in 0..hits(&id) {
            if hero.unit.hp <= 0 {
                break;
            }
            let loss = self.mitigate(hero, power, mob.id, id == "lunge");
            if mob.collector() && !mob.nova && mob.ward_owner == 0 && loss > 0 {
                mob.unit.hp = (mob.unit.hp + loss / 2).min(mob.unit.max);
            }
            if !mob.on_hit.is_empty() && loss > 0 && loss < hero.unit.hp {
                let key = mob.on_hit.clone();
                let tier_value = mob.innate_tier;
                let count = mob.stacks;
                self.apply(
                    &mut Actor::Hero(&mut *hero),
                    &key,
                    tier_value,
                    count,
                    7,
                    -mob.id,
                    0,
                );
            }
            self.monster_damage(mob.id, hero, loss);
        }
        if !shielded && !id.is_empty() && hero.unit.hp > 0 {
            let mut source = Actor::Mob(&mut *mob);
            let mut target = Actor::Hero(&mut *hero);
            self.after_hit(&mut source, &mut target, &id, tier, fraction);
        }
    }

    fn effects(&mut self, target: &mut Actor<'_>) {
        let now = self.battle.now;
        let mut sourced = std::mem::take(&mut target.unit_mut().sourced);
        let markers: Vec<SourceEffect> = sourced.keys().cloned().collect();
        let mut stopped = false;
        for marker in markers {
            let Some(dot) = sourced.get_mut(&marker) else {
                continue;
            };
            let key = marker.key.clone();
            let source_id = dot.source;
            let due = dot.next <= now && dot.next <= dot.end;
            if due {
                dot.next += period(&key);
                let caster_power = if source_id > 0 {
                    self.heroes
                        .get(&source_id)
                        .map_or(0, |hero| hero.attack_power())
                } else {
                    self.battle
                        .mobs
                        .get(&-source_id)
                        .filter(|mob| mob.id != target.id())
                        .map_or(0, |mob| mob.attack)
                };
                let damage = match key.as_str() {
                    "burn" => 2 * dot.count,
                    "bleed" => {
                        let base = 1.max(target.unit().max / 100) + dot.count;
                        base * if target.unit().count("deep_wound") > 0 {
                            2
                        } else {
                            1
                        }
                    }
                    "poison_stack" => {
                        let value = dot.count;
                        dot.count -= 1;
                        value
                    }
                    "curse_dot" => dot.count + caster_power * (dot.tier + 1) / 20,
                    _ => 0,
                };
                if damage > 0 && source_id > 0 {
                    if target.mob().is_some() {
                        if self.heroes.contains_key(&source_id)
                            && let Some(mut caster) = self.heroes.shift_remove(&source_id)
                        {
                            if let Some(mob) = target.mob_mut() {
                                self.hit_mob(&mut caster, mob, damage, false, true);
                            }
                            self.heroes.insert(caster.id, caster);
                        }
                    } else {
                        let hostile = match (self.heroes.get(&source_id), target.hero()) {
                            (Some(caster), Some(hero)) => self.hostile(caster, hero),
                            _ => false,
                        };
                        if hostile && let Some(mut caster) = self.heroes.shift_remove(&source_id) {
                            if let Some(hero) = target.hero_mut() {
                                let duel = hero.active();
                                self.duel_hit_heroes(&mut caster, hero, damage, true, false);
                                let ended = hero.unit.hp <= 0 || (duel && !hero.active());
                                self.heroes.insert(caster.id, caster);
                                if ended {
                                    stopped = true;
                                    break;
                                }
                            } else {
                                self.heroes.insert(caster.id, caster);
                            }
                        }
                    }
                } else if damage > 0 && source_id < 0 {
                    let living = target.hero().is_some_and(|hero| hero.unit.hp > 0);
                    if living && let Some(hero) = target.hero_mut() {
                        self.revenge_on_damage(hero, damage);
                        let loss = hero.unit.hp.min(damage);
                        self.monster_damage(-source_id, hero, loss);
                    }
                }
                if target.unit().hp <= 0 {
                    stopped = true;
                    break;
                }
            }
            if dot.end <= now || dot.count == 0 {
                let removed = marker;
                let life_decay = removed.key == "life_decay";
                sourced.shift_remove(&removed);
                if life_decay {
                    target.unit_mut().update_maximum();
                }
            }
        }
        target.unit_mut().sourced = sourced;
        if stopped {
            return;
        }
        target
            .unit_mut()
            .disruption
            .retain(|_, mark| mark.end > now);
        let keys: Vec<String> = target.unit().effects.keys().cloned().collect();
        for key in keys {
            let mut remove = false;
            let mut heal = 0;
            if let Some(effect) = target.unit_mut().effects.get_mut(&key) {
                if effect.next <= now && effect.next <= effect.end {
                    effect.next += period(&key);
                    let n = effect.count;
                    if key == "touch_of_nature" {
                        heal += 5 * n;
                    }
                    if key == "druid_regen" {
                        heal += 6;
                    }
                    if key == "ramp_run" {
                        effect.count = (n + 1).min(12);
                    }
                }
                if (effect.end > 0 && effect.end <= now) || effect.count <= 0 {
                    if key == "bulwark_shield" {
                        heal += effect.absorbed * 30 / 100;
                    }
                    remove = true;
                }
            }
            if heal > 0 {
                target.unit_mut().heal(heal);
            }
            if remove {
                target.unit_mut().effects.remove(&key);
            }
        }
    }

    fn actor_point(&self, actor: &Actor<'_>) -> Option<Point> {
        match actor {
            Actor::Hero(hero) => self.pos(hero.id),
            Actor::Mob(mob) => mob.point,
        }
    }

    fn knockback(&mut self, target: &mut Actor<'_>, from: Point) {
        if target.unit().count("displacement_immune") > 0 {
            return;
        }
        if target
            .mob()
            .is_some_and(|mob| mob.species == "black_dragon")
        {
            return;
        }
        let moved = match target {
            Actor::Hero(hero) => self.world.push(hero.id, from, self.battle.now),
            Actor::Mob(_) => false,
        };
        if moved {
            target.unit_mut().take("nature_root");
        }
    }

    /// The same equipped action uses the same combo and stack rules for heroes
    /// and monsters. Mirrors Java `weaponPower`.
    fn weapon_power(
        &mut self,
        source: &mut Actor<'_>,
        target: &mut Actor<'_>,
        id: &str,
        tier: i32,
        basic: bool,
        mut power: f64,
    ) -> i32 {
        let fraction = target.unit().hp as f64 / target.unit().max.max(1) as f64;
        let gap = match (self.actor_point(source), self.actor_point(target)) {
            (Some(a), Some(b)) => {
                distance(a, b)
                    - if source.mob().is_some() {
                        source.unit().radius
                    } else {
                        target.unit().radius
                    }
            }
            _ => 0.0,
        };
        if let Some(hero) = target.hero_mut() {
            hero.unit.impact = hero.cast.as_ref().map_or(0, |cast| cast.end);
        }
        let winding = target.unit().impact > 0;
        let scheduled = target.unit().impact;
        match id {
            "poisoned_cut" => self.debuff(source, target, "poison_stack", tier, tier + 1, 50),
            "flurry" => self.buff(source, "flow", tier, 1, 1),
            "auto_attack_longsword" => {
                if source.unit().count("measured_swing") >= 2 {
                    power += 3.0 * tier as f64;
                }
            }
            "execute" => {
                if source.unit_mut().take("execution_window") > 0 {
                    power += 5.0 * tier as f64;
                }
                if fraction < 0.4 {
                    power += 5.0 * tier as f64;
                }
            }
            "auto_attack_scimitar" => self.debuff(source, target, "bleed", tier, tier, 50),
            "gouge" => self.debuff(source, target, "deep_wound", tier, 1, 1),
            "auto_attack_flail" => {
                if Self::shielded(target) {
                    power *= 2.0;
                }
            }
            "shatter" => {
                for key in SHIELDS {
                    if let Some(shield) = target.unit_mut().effects.get_mut(key)
                        && shield.count > 0
                    {
                        shield.count -= shield.count * 35 / 100;
                    }
                }
            }
            "rattle" => self.debuff(source, target, "rattled", tier, 1, 1),
            "bonk" => {
                let source_id = source.source_id();
                let removed = target
                    .unit_mut()
                    .sourced
                    .shift_remove(&SourceEffect {
                        key: "rattled".to_string(),
                        source: source_id,
                    })
                    .is_some();
                if removed || target.unit().impact > 0 {
                    let duration = tier.min(5) as i64 * 100;
                    self.apply(target, "bonk_stun", tier, 1, 1, source_id, duration);
                }
                if target.unit().impact > 0 {
                    target.unit_mut().impact = 0;
                    self.debuff(source, target, "silenced", tier, 1, 1);
                }
            }
            "waraxe_blood_rush" => self.buff(source, "blood_rush", tier, 1, 1),
            "auto_attack_trident" | "auto_attack_long_spear" | "lunge" | "impale" => {
                power = (power.round() * (0.5 + 0.75 * gap.clamp(0.0, 2.0)))
                    .round()
                    .max(1.0);
                if id == "auto_attack_trident" {
                    self.debuff(source, target, "trident_slow", tier, 1, 1);
                }
                if id == "auto_attack_long_spear" {
                    self.debuff(source, target, "spear_slow", tier, 1, 1);
                }
                if id == "impale" && gap >= 2.0 {
                    self.debuff(source, target, "impale_slow", tier, 1, 1);
                }
            }
            "reaping_edge" => {
                if fraction < 0.5 {
                    power += 2.0;
                }
            }
            "curse" => {
                self.debuff(source, target, "curse_dot", tier, 2 + tier * 2, 50);
                return 0;
            }
            "kindle" | "firebolt" => {
                let count = (if basic { 1 } else { 2 }) + (tier - 1) / 2;
                self.apply(target, "burn", tier, count, 5, source.source_id(), 0);
            }
            "auto_attack_s_staff" => self.debuff(source, target, "chilled", tier, 1, 1),
            "dstaff_entangling_roots" => {
                let chilled = target.unit_mut().take("chilled");
                let key = if chilled > 0 {
                    "nature_root"
                } else {
                    "chilled"
                };
                self.debuff(source, target, key, tier, 1, 1);
                self.buff(source, "druid_regen", tier, 1, 1);
            }
            "gbow_confident_shot" => {
                power += (tier + 1) as f64 * source.unit().count("trained_shot") as f64;
            }
            "auto_attack_recurve_bow" => {
                let now = self.battle.now;
                let duration =
                    self.ability("disrupt").map_or(0, |row| row.duration_ms()) as i64 / 10;
                let source_id = source.source_id();
                let unit = target.unit_mut();
                let mark = unit.disruption.entry(source_id).or_default();
                if mark.order == 0 {
                    unit.effect_sequence += 1;
                    let order = unit.effect_sequence;
                    let mark = unit.disruption.get_mut(&source_id).expect("mark");
                    mark.order = order;
                }
                let mark = unit.disruption.get_mut(&source_id).expect("mark");
                mark.source = source_id;
                mark.tier = tier;
                mark.count = (mark.count + 1).min(3);
                mark.end = now + duration;
            }
            "rbow_silencing_arrow" => {
                let now = self.battle.now;
                let source_id = source.source_id();
                let marks = target.unit_mut().disruption.remove(&source_id);
                if let Some(marks) = marks
                    && marks.end > now
                {
                    let duration = 20 + 50 * marks.count as i64;
                    self.apply(target, "silenced", tier, 1, 1, source_id, duration);
                    target.unit_mut().impact = 0;
                }
            }
            "aspis_shield_slam" => {
                if let Some(from) = self.actor_point(source) {
                    self.knockback(target, from);
                }
                if target.mob().is_some() {
                    target.unit_mut().impact = 0;
                }
                self.debuff(source, target, "aspis_stun", tier, 1, 1);
            }
            _ => {}
        }
        if winding
            && target
                .mob()
                .is_some_and(|mob| mob.species == "black_dragon")
        {
            target.unit_mut().impact = scheduled;
        }
        if winding && target.mob().is_some() && target.unit().impact == 0 {
            let from = source.source_id();
            let to = target.id();
            self.event("broken", from, to, id, 0);
        }
        let should_interrupt = target.hero().is_some_and(|hero| {
            hero.cast.is_some() && (target.unit().impact == 0 || hero.controlled())
        });
        if should_interrupt && let Some(hero) = target.hero_mut() {
            self.interrupt_hero(hero);
        }
        power.round().max(1.0) as i32
    }

    fn after_hit(
        &mut self,
        source: &mut Actor<'_>,
        target: &mut Actor<'_>,
        id: &str,
        tier: i32,
        fraction: f64,
    ) {
        match id {
            "auto_attack_longsword" => {
                self.apply(source, "measured_swing", tier, 1, 3, source.source_id(), 0);
                if source.unit().count("measured_swing") == 3 {
                    source.unit_mut().take("measured_swing");
                    self.buff(source, "execution_window", tier, 1, 1);
                }
            }
            "auto_attack_great_bow" => self.buff(source, "trained_shot", tier, 1, 5),
            "gbow_confident_shot" => {
                let trained = source.unit_mut().take("trained_shot");
                if trained > 0 {
                    self.buff(source, "confident_shot", tier, trained, i32::MAX);
                }
            }
            "reaping_edge" => {
                if fraction < 0.5 {
                    source.unit_mut().heal(10);
                }
            }
            "harvest" => source.unit_mut().heal(if fraction < 0.4 { 50 } else { 30 }),
            "flurry" => {
                let source_id = source.source_id();
                let poison = target.unit_mut().sourced.shift_remove(&SourceEffect {
                    key: "poison_stack".to_string(),
                    source: source_id,
                });
                let Some(poison) = poison else {
                    return;
                };
                for _ in 0..poison.count {
                    if target.unit().hp <= 0 {
                        break;
                    }
                    if target.mob().is_some() {
                        let Some(hero) = source.hero_mut() else {
                            break;
                        };
                        let Some(mob) = target.mob_mut() else {
                            break;
                        };
                        self.hit_mob(hero, mob, poison.count, true, true);
                    } else if source.mob().is_some() {
                        let (Some(mob), Some(hero)) = (source.mob_mut(), target.hero_mut()) else {
                            break;
                        };
                        self.monster_damage(mob.id, hero, poison.count);
                    } else if let (Some(source_hero), Some(target_hero)) =
                        (source.hero_mut(), target.hero_mut())
                    {
                        let duel = target_hero.active();
                        self.duel_hit_heroes(source_hero, target_hero, poison.count, true, false);
                        if duel && !target_hero.active() {
                            break;
                        }
                    } else {
                        break;
                    }
                }
            }
            "guard_cut" => self.debuff(source, target, "guard_cut", tier, 1, 10),
            "shatter" => self.debuff(source, target, "shattered_defense", tier, 1, 1),
            "auto_attack_waraxe" => {
                if source.unit().count("blood_rush") > 0 {
                    self.debuff(source, target, "guard_cut", tier, 1, 10);
                }
            }
            "rend" => {
                let stacks = target.unit_mut().take("guard_cut");
                if stacks > 0 {
                    self.debuff(source, target, "torn_guard", tier, stacks, 10);
                }
            }
            "life_fracture" => {
                let protected = target.mob().is_some_and(|mob| {
                    mob.prison_ticks > 0 || mob.ward_ticks > 0 || mob.species == "black_dragon"
                });
                if protected {
                    return;
                }
                self.debuff(source, target, "life_decay", tier, 1, 10);
                target.unit_mut().update_maximum();
            }
            _ => {}
        }
    }

    fn end_duel_from_hero(&mut self, hero: &mut Hero, defeat: bool) {
        if hero.opponent == 0 {
            return;
        }
        let opponent_id = hero.opponent;
        let Some(mut opponent) = self.heroes.shift_remove(&opponent_id) else {
            Self::end_duel_solo(self, hero, defeat);
            return;
        };
        self.end_duel_between(hero, &mut opponent, defeat);
        self.heroes.insert(opponent.id, opponent);
    }

    fn end_duel_solo(&mut self, hero: &mut Hero, defeat: bool) {
        if hero.active() {
            self.cancel_hero(hero);
            hero.unit.clear_effects();
            hero.disengage();
            hero.unit.max = hero.unit.original;
            if defeat {
                self.world.stop(hero.id, self.battle.now);
                hero.unit.hp = hero.unit.max;
                hero.cooldowns.clear();
                hero.gcd = 0;
                hero.unit.next_attack = 0;
            }
        }
        hero.invited = false;
        hero.opponent = 0;
        hero.duel_start = None;
        hero.message = if defeat {
            "Duel lost".to_string()
        } else {
            "Duel ended".to_string()
        };
    }

    fn end_duel_between(&mut self, hero: &mut Hero, opponent: &mut Hero, defeat: bool) {
        if hero.opponent == 0 {
            return;
        }
        let hero_id = hero.id;
        let opponent_id = opponent.id;
        for (player_id, player) in [(hero_id, &mut *hero), (opponent_id, &mut *opponent)] {
            if player.active() {
                self.cancel_hero(player);
                player.unit.clear_effects();
                player.disengage();
                player.unit.max = player.unit.original;
                if defeat {
                    self.world.stop(player.id, self.battle.now);
                    player.unit.hp = player.unit.max;
                    player.cooldowns.clear();
                    player.gcd = 0;
                    player.unit.next_attack = 0;
                }
            }
            player.invited = false;
            player.opponent = 0;
            player.duel_start = None;
            player.message = if defeat {
                if player_id == hero_id {
                    "Duel lost".to_string()
                } else {
                    "Duel won".to_string()
                }
            } else {
                "Duel ended".to_string()
            };
        }
    }

    fn in_range_mob_direct(&self, hero: &Hero, mob: &Mob, range: f64) -> bool {
        let Some(point) = mob.point else {
            return false;
        };
        self.in_range_point(hero, point, mob.unit.radius, false, mob.id, range)
    }

    fn hero_point_or_origin(hero: &Hero, world: &World) -> Point {
        world
            .snapshot(hero.id)
            .map_or_else(|| Point::new(0, 0, 0), |snapshot| snapshot.position)
    }

    pub fn turn_hero(&mut self, hero_id: i64, pending: &mut Vec<usize>) {
        let Some(mut hero) = self.heroes.shift_remove(&hero_id) else {
            return;
        };
        let now = self.battle.now;
        if hero.unit.hp <= 0 {
            if now >= hero.revive {
                self.world.revive(hero.id);
                hero.unit.hp = hero.unit.max;
                self.event("revive", hero.id, 0, "", 0);
            }
            self.heroes.insert(hero.id, hero);
            return;
        }
        if hero.opponent != 0 {
            let expired = hero.opponent != 0
                && if hero.active() {
                    hero.duel_start.is_some_and(|start| {
                        distance(start, Self::hero_point_or_origin(&hero, self.world)) > 30.0
                    })
                } else {
                    now >= hero.expires
                };
            if expired {
                let other_id = hero.opponent;
                let invitation = !hero.active();
                self.end_duel_from_hero(&mut hero, false);
                if invitation {
                    hero.message = "Duel invitation expired".to_string();
                    if let Some(mut other) = self.heroes.shift_remove(&other_id) {
                        other.message = "Duel invitation expired".to_string();
                        self.heroes.insert(other.id, other);
                    }
                }
            }
        }
        {
            let mut actor = Actor::Hero(&mut hero);
            self.effects(&mut actor);
        }
        if hero.unit.hp <= 0 {
            self.heroes.insert(hero.id, hero);
            return;
        }
        let snapshot = self.world.snapshot(hero.id);
        if snapshot.as_ref().is_some_and(|snapshot| {
            snapshot.owner == crate::game::models::movement::MovementOwner::Manual
        }) && now - hero.heading_tick > 10
            && let Some(edge) = self.world.location(hero.id)
            && edge.end != edge.start
        {
            hero.dx = edge.end.x - edge.start.x;
            hero.dz = edge.end.y - edge.start.y;
            hero.heading_tick = now;
        }
        if hero.rooted() {
            self.world.stop(hero.id, now);
        }
        if hero.controlled() {
            self.interrupt_hero(&mut hero);
            self.heroes.insert(hero.id, hero);
            return;
        }
        if snapshot.as_ref().is_some_and(|snapshot| {
            snapshot.owner == crate::game::models::movement::MovementOwner::Forced
        }) {
            self.heroes.insert(hero.id, hero);
            return;
        }
        if now >= hero.next_stride
            && hero.ring("starling_ring")
            && snapshot.as_ref().is_some_and(|snapshot| snapshot.moving)
        {
            self.event("ring", hero.id, 0, "run", 0);
            hero.next_stride = now + 72;
        }
        let speed = (100
            + hero.stat("move_speed_percent")
            + 50 * hero.unit.count("run_away")
            + 5 * hero.unit.count("ramp_run")
            + hero.necklace_speed("verdant")
            - 20 * hero.unit.count("lunge_recovery")
            - slow(&hero.unit))
        .max(10);
        self.world.speed(hero.id, speed);
        if hero.cast.is_some() {
            if !hero.committed && now >= hero.execution_at {
                if let Some(cast) = hero.cast.clone() {
                    let at = hero.execution_at;
                    self.commit_hero(&mut hero, &cast, at);
                }
                hero.committed = true;
            }
            let finished = hero.cast.as_ref().is_some_and(|cast| now >= cast.end);
            if finished {
                let cast = hero.cast.take();
                if let Some(cast) = cast {
                    if !hero.committed {
                        let at = hero.execution_at;
                        self.commit_hero(&mut hero, &cast, at);
                    }
                    self.resolve_hero(&mut hero, &cast);
                }
            }
            self.heroes.insert(hero.id, hero);
            return;
        }
        if hero.inspected != 0 && !self.inspectable(&hero, hero.inspected) {
            hero.inspected = 0;
        }
        if hero.target == 0 {
            if now >= hero.rest {
                if hero.unit.hp < hero.unit.max && hero.ring("mossbound_ring") {
                    self.event("ring", hero.id, 0, "rest", 0);
                }
                hero.unit.heal(9 + hero.stat("base_regen"));
                hero.rest = now + 100;
            }
            self.heroes.insert(hero.id, hero);
            return;
        }
        let target_id = hero.target;
        let Some(victim) = self.victim(&hero, target_id) else {
            self.cancel_hero(&mut hero);
            self.heroes.insert(hero.id, hero);
            return;
        };
        let alive = match victim {
            Victim::Hero(id) => self
                .heroes
                .get(&id)
                .is_some_and(|target| target.unit.hp > 0 && target.unit.count("stealth") == 0),
            Victim::Mob(id) => self
                .battle
                .mobs
                .get(&id)
                .is_some_and(|mob| mob.unit.hp > 0 && mob.unit.count("stealth") == 0),
        };
        let far = match (self.pos(hero.id), self.located(victim)) {
            (Some(p), Some((q, _, _, _))) => distance(p, q) > 30.0,
            _ => true,
        };
        if !alive || far {
            self.cancel_hero(&mut hero);
            self.heroes.insert(hero.id, hero);
            return;
        }
        if self.world.snapshot(hero.id).is_some_and(|snapshot| {
            snapshot.owner == crate::game::models::movement::MovementOwner::Manual
        }) {
            self.heroes.insert(hero.id, hero);
            return;
        }
        if hero.pending_skill != 0 {
            let slot = hero.pending_skill;
            let key = hero.action(slot, self.items);
            let usable = self.ability(&key).is_some();
            if !usable || hero.rooted() || hero.unit.count("silenced") > 0 {
                hero.pending_skill = 0;
                self.world.stop(hero.id, now);
            } else if let Some(row) = self.ability(&key).cloned() {
                if self.in_range_victim(&hero, victim, row.trigger_range() as f64) {
                    hero.pending_skill = 0;
                    pending.push(slot);
                } else if now >= hero.route {
                    hero.route = now + 40;
                    let is_hero = matches!(victim, Victim::Hero(_));
                    let target_id = match victim {
                        Victim::Hero(id) => id,
                        Victim::Mob(id) => id,
                    };
                    if !self.chase_target(&hero, victim, is_hero, target_id) {
                        self.cancel_hero(&mut hero);
                    }
                }
            }
            self.heroes.insert(hero.id, hero);
            return;
        }
        let basic_key = hero.action(0, self.items);
        let in_basic_range = self
            .ability(&basic_key)
            .map(|row| self.in_range_victim(&hero, victim, row.trigger_range() as f64))
            .unwrap_or(false);
        if in_basic_range {
            if self
                .world
                .snapshot(hero.id)
                .is_some_and(|snapshot| snapshot.moving)
            {
                self.world.stop(hero.id, now);
            }
            pending.push(0);
        } else if !hero.manual && !hero.rooted() && now >= hero.route {
            hero.route = now + 40;
            let is_hero = matches!(victim, Victim::Hero(_));
            let target_id = match victim {
                Victim::Hero(id) => id,
                Victim::Mob(id) => id,
            };
            if !self.chase_target(&hero, victim, is_hero, target_id) {
                self.cancel_hero(&mut hero);
                hero.message = "No clear approach".to_string();
            }
        }
        self.heroes.insert(hero.id, hero);
    }

    pub fn turn_mob(&mut self, mob_id: i64) {
        let Some(mut mob) = self.battle.mobs.shift_remove(&mob_id) else {
            return;
        };
        let now = self.battle.now;
        if mob.ward_owner != 0 {
            let expired = now >= mob.ward_end
                || !self.heroes.get(&mob.ward_owner).is_some_and(|owner| {
                    owner.unit.hp > 0
                        && mob.point.is_some_and(|point| {
                            self.pos(owner.id)
                                .is_some_and(|owner_point| distance(owner_point, point) <= 16.0)
                        })
                });
            if expired {
                let owner_id = mob.ward_owner;
                mob.ward_owner = 0;
                mob.seals = 0;
                mob.unit.hp = mob.unit.original;
                mob.unit.clear_effects();
                if let Some(owner) = self.heroes.get_mut(&owner_id) {
                    owner.message = if mob.collector() {
                        "Veyl collected the debt.".to_string()
                    } else {
                        format!("The eclipse restored {}.", mob.seal_name(self.monsters))
                    };
                }
            }
        }
        if mob.ward_ticks > 0 && mob.unit.hp == mob.unit.original {
            mob.seals = 0;
        }
        if mob.prisoner != 0 {
            let prisoner_id = mob.prisoner;
            let trapped = self.heroes.get(&prisoner_id).is_some_and(|trapped| {
                trapped.unit.hp > 0 && trapped.unit.count("bone_prison") > 0
            });
            if now >= mob.prison_end || !trapped {
                if let Some(trapped) = self.heroes.get_mut(&prisoner_id) {
                    trapped.unit.take("bone_prison");
                    trapped.message = "The prison held. Ossivar regenerated!".to_string();
                }
                mob.unit.hp = mob.unit.original;
                mob.unit.max = mob.unit.original;
                mob.seals = 0;
                mob.prisoner = 0;
                mob.unit.clear_effects();
            }
        }
        if mob.prison_ticks > 0 && mob.unit.hp == mob.unit.original {
            mob.seals = 0;
        }
        {
            let mut actor = Actor::Mob(&mut mob);
            self.effects(&mut actor);
        }
        if mob.unit.hp <= 0 {
            self.battle.mobs.insert(mob.id, mob);
            return;
        }
        let stunned = mob.unit.count("bonk_stun") + mob.unit.count("aspis_stun") > 0;
        if stunned {
            mob.unit.impact = 0;
        }
        let victim_id = if mob.unit.impact > 0 {
            mob.victim
        } else {
            mob.target
        };
        let victim = self
            .heroes
            .get(&victim_id)
            .filter(|victim| {
                victim.unit.hp > 0
                    && victim.unit.count("stealth") == 0
                    && mob.point.is_some()
                    && self.pos(victim.id).is_some()
            })
            .map(|_| victim_id);
        let close = victim.is_some_and(|victim_id| {
            let Some(victim) = self.heroes.get(&victim_id) else {
                return false;
            };
            self.in_range_mob_direct(victim, &mob, mob.reach)
        });
        if mob.unit.impact > 0 && now >= mob.unit.impact {
            let cast_key = mob.cast_key();
            let impact = mob.unit.impact;
            if mob.nova {
                self.event("monster_impact", mob.id, mob.victim, &cast_key, impact);
                let affected: Vec<i64> = self
                    .members
                    .iter()
                    .copied()
                    .filter(|id| {
                        self.heroes.get(id).is_some_and(|hero| {
                            hero.unit.hp > 0
                                && self.in_range_mob_direct(hero, &mob, mob.nova_radius as f64)
                        })
                    })
                    .collect();
                let shares = if mob.collector() {
                    affected.len() as i32
                } else {
                    1
                };
                for id in affected {
                    if let Some(mut hero) = self.heroes.shift_remove(&id) {
                        self.incoming(&mut mob, &mut hero, shares);
                        self.heroes.insert(hero.id, hero);
                    }
                }
            } else if !mob.area_event.is_empty() {
                self.event(&mob.area_event, mob.id, mob.victim, &mob.species, impact);
                let affected: Vec<i64> = self
                    .members
                    .iter()
                    .copied()
                    .filter(|id| {
                        self.heroes.get(id).is_some_and(|hero| {
                            hero.unit.hp > 0 && self.in_range_mob_direct(hero, &mob, mob.reach)
                        })
                    })
                    .collect();
                for id in affected {
                    if let Some(mut hero) = self.heroes.shift_remove(&id) {
                        self.incoming(&mut mob, &mut hero, 1);
                        self.heroes.insert(hero.id, hero);
                    }
                }
            } else if close && mob.target == mob.victim {
                self.event("monster_impact", mob.id, mob.victim, &mob.species, impact);
                if let Some(mut hero) = self.heroes.shift_remove(&victim_id) {
                    self.incoming(&mut mob, &mut hero, 1);
                    self.heroes.insert(hero.id, hero);
                }
            }
            mob.unit.impact = 0;
        } else if close
            && !stunned
            && mob.unit.impact == 0
            && now >= mob.unit.next_attack
            && !(mob.unit.count("silenced") > 0 && mob.basic.is_empty() && mob.reach > 2.0)
        {
            let victim_id = victim.expect("close implies victim");
            mob.victim = victim_id;
            let enraged = mob.unit.hp * 2 <= mob.unit.original;
            let mut delay = if enraged && mob.enraged_delay > 0 {
                mob.enraged_delay
            } else {
                mob.delay
            };
            let mut interval = if enraged && mob.enraged_interval > 0 {
                mob.enraged_interval
            } else {
                mob.interval
            };
            let speed =
                mob.speed + 30 * mob.unit.count("flow") + 5 * mob.unit.count("trained_shot");
            if mob.nova_radius > 0 {
                mob.casts += 1;
                mob.nova = mob.casts % 2 == 0;
            } else {
                mob.nova = false;
            }
            if mob.nova {
                delay = if mob.nova_delay > 0 {
                    mob.nova_delay
                } else {
                    delay + 45
                };
            }
            mob.pending = mob.basic.clone();
            if mob.unit.count("silenced") == 0 {
                for action in &mob.skills {
                    let Some(row) = self.ability(action) else {
                        continue;
                    };
                    if now < mob.cooldowns.get(action).copied().unwrap_or(0) {
                        continue;
                    }
                    let range = mob.reach.min(row.trigger_range() as f64);
                    let Some(victim) = self.heroes.get(&victim_id) else {
                        continue;
                    };
                    if !self.in_range_mob_direct(victim, &mob, range) {
                        continue;
                    }
                    let cooldown = row.cooldown_ms() as i64
                        * (100 + 15 * mob.unit.count("rattled") - mob.reduction).max(10) as i64
                        / 1000;
                    mob.cooldowns.insert(action.clone(), now + cooldown);
                    mob.pending = action.clone();
                    break;
                }
            }
            if delay == 0
                && let Some(row) = self.ability(&mob.pending)
            {
                delay = (row.cast_time_ms() + row.execution_time_ms()) / 10;
            }
            delay = (delay * 100 / speed.max(1)).max(5);
            delay = (delay + 4) / 5 * 5;
            if interval == 0 {
                interval = if mob.pending == mob.basic { 150 } else { 250 };
            }
            interval = (interval * 100 / speed.max(1)).max(delay + 5);
            mob.windup_start = now;
            mob.unit.impact = now + delay as i64;
            mob.unit.next_attack = now + interval as i64;
            self.event("swing", mob.id, victim_id, &mob.cast_key(), delay as i64);
        }
        let hold = stunned || mob.unit.impact > 0 || mob.unit.count("nature_root") > 0;
        let _ = hold;
        if mob.target != 0 || mob.unit.hp == mob.unit.max {
            mob.next_heal = now + 500;
        } else if now >= mob.next_heal {
            mob.unit.heal(mob.regen);
            mob.next_heal = now + 100;
        }
        self.battle.mobs.insert(mob.id, mob);
    }

    /// Run one hero turn and return the action slots that should be resolved
    /// as ability events. The caller processes those events before the next
    /// hero or monster turn.
    pub fn hero_turn(&mut self, tick: i64, hero_id: i64) -> Vec<usize> {
        self.battle.now = tick;
        if self.battle.settled {
            return Vec::new();
        }
        let mut pending = Vec::new();
        self.turn_hero(hero_id, &mut pending);
        pending
    }

    /// Run monster turns for this region. Heroes have already had their turns
    /// and queued ability events in this tick.
    pub fn monster_turns(&mut self, tick: i64) {
        self.battle.now = tick;
        if self.battle.settled {
            return;
        }
        let mobs: Vec<i64> = self
            .battle
            .mobs
            .iter()
            .filter(|(_, mob)| mob.unit.hp > 0)
            .map(|(id, _)| *id)
            .collect();
        for id in mobs {
            self.turn_mob(id);
        }
    }

    pub fn settle_arena(&mut self, tick: i64) {
        self.battle.settled = true;
        self.battle.now = tick;
        for id in self.members.clone() {
            if let Some(mut hero) = self.heroes.shift_remove(&id) {
                let now = self.battle.now;
                self.cancel_hero(&mut hero);
                self.world.stop(hero.id, now);
                self.heroes.insert(hero.id, hero);
            }
        }
    }

    fn visible_effects(
        &self,
        unit: &Unit,
        is_mob: Option<&Mob>,
        viewer: &Hero,
    ) -> BTreeMap<String, EffectView> {
        let is_viewer = match is_mob {
            Some(_) => false,
            None => unit.id == viewer.id,
        };
        let ward = is_mob.is_some_and(|mob| mob.ward_owner != 0);
        if unit.sourced.is_empty() && unit.disruption.is_empty() && !ward {
            return unit
                .effects
                .iter()
                .map(|(key, effect)| (key.clone(), effect.into()))
                .collect();
        }
        let mut result: BTreeMap<String, EffectView> = unit
            .effects
            .iter()
            .map(|(key, effect)| (key.clone(), effect.into()))
            .collect();
        for (marker, dot) in &unit.sourced {
            let total = result.entry(marker.key.clone()).or_default();
            total.count += dot.count;
            total.end = total.end.max(dot.end);
            total.tier = total.tier.max(dot.tier);
        }
        if (is_viewer || self.battle.region == "arena") && unit.disruption.len() == 1 {
            if let Some(mark) = unit.disruption.values().next() {
                result.insert("disrupt".to_string(), mark.into());
            }
        } else if is_viewer && !unit.disruption.is_empty() {
            let mut marks = EffectView {
                count: unit.disrupt_stacks(),
                ..Default::default()
            };
            for mark in unit.disruption.values() {
                marks.end = marks.end.max(mark.end);
                marks.tier = marks.tier.max(mark.tier);
            }
            result.insert("disrupt".to_string(), marks);
        } else if let Some(mark) = unit.disruption.get(&viewer.id) {
            result.insert("disrupt".to_string(), mark.into());
        }
        if let Some(mob) = is_mob
            && mob.ward_owner != 0
        {
            let ward = EffectView {
                source: mob.ward_owner,
                end: mob.ward_end,
                count: 3 - mob.seals,
                ..Default::default()
            };
            result.insert(
                if mob.collector() {
                    "blood_contract".to_string()
                } else {
                    "sun_seal".to_string()
                },
                ward,
            );
        }
        result
    }

    pub fn frame(&mut self, viewer_id: i64) -> Frame {
        let now = self.battle.now;
        let Some(mut viewer) = self.heroes.shift_remove(&viewer_id) else {
            return Frame::empty();
        };
        let mut people: BTreeMap<i64, Status> = BTreeMap::new();
        for (id, hero) in self.heroes.iter() {
            people.insert(
                *id,
                Status {
                    hp: hero.unit.hp,
                    max: hero.unit.max,
                    target: hero.target,
                    name: Some(hero.name.clone()),
                    effects: self.visible_effects(&hero.unit, None, &viewer),
                    cast: hero.cast.as_ref().map(Into::into),
                    windup: None,
                    hostile: Some(self.hostile(&viewer, hero)),
                },
            );
        }
        people.insert(
            viewer.id,
            Status {
                hp: viewer.unit.hp,
                max: viewer.unit.max,
                target: viewer.target,
                name: Some(viewer.name.clone()),
                effects: self.visible_effects(&viewer.unit, None, &viewer),
                cast: viewer.cast.as_ref().map(Into::into),
                windup: None,
                hostile: Some(false),
            },
        );
        let mut enemies: BTreeMap<i64, Status> = BTreeMap::new();
        for (id, mob) in self.battle.mobs.iter() {
            let show = mob.unit.impact > now
                || !mob.basic.is_empty()
                || mob.unit.hp != mob.unit.original
                || !mob.unit.effects.is_empty()
                || !mob.unit.sourced.is_empty()
                || mob.unit.disruption.contains_key(&viewer.id);
            if !show {
                continue;
            }
            let windup = if mob.unit.hp > 0 && mob.unit.impact > now {
                Some(Windup {
                    key: mob.cast_key(),
                    victim: mob.victim,
                    start: mob.windup_start,
                    end: mob.unit.impact,
                    reach: (if mob.nova {
                        mob.nova_radius as f64
                    } else {
                        mob.reach
                    }) + mob.unit.radius,
                    yaw: None,
                })
            } else {
                None
            };
            enemies.insert(
                *id,
                Status {
                    hp: mob.unit.hp,
                    max: mob.unit.max,
                    target: mob.target,
                    name: None,
                    effects: self.visible_effects(&mob.unit, Some(mob), &viewer),
                    cast: None,
                    windup,
                    hostile: None,
                },
            );
        }
        let mut timers: BTreeMap<String, i64> = BTreeMap::new();
        for (slot, slot_name) in SLOTS.iter().enumerate().skip(1) {
            let Some(item) = viewer.worn.get(*slot_name) else {
                continue;
            };
            let end = viewer.cooldowns.get(&item.uid).copied().unwrap_or(0);
            let action = viewer.action(slot, self.items);
            if end > now && !action.is_empty() {
                timers.insert(action, end);
            }
        }
        if self.battle.region == "arena" && !people.contains_key(&viewer.id) {
            people.insert(
                viewer.id,
                Status {
                    hp: viewer.unit.hp,
                    max: viewer.unit.max,
                    target: 0,
                    name: Some(viewer.name.clone()),
                    effects: BTreeMap::new(),
                    cast: None,
                    windup: None,
                    hostile: Some(false),
                },
            );
        }
        viewer.foes.retain(|_, until| *until > now);
        let opponent_name = self
            .heroes
            .get(&viewer.opponent)
            .map(|hero| hero.name.clone())
            .unwrap_or_default();
        let frame = Frame {
            tick: now,
            resources: Vec::new(),
            heroes: people,
            monsters: enemies,
            events: self.battle.events.clone(),
            cooldowns: timers,
            gcd: viewer.gcd,
            message: std::mem::take(&mut viewer.message),
            opponent: viewer.opponent,
            invited: viewer.invited,
            duel: viewer.active(),
            opponent_name,
            pvp: self.open_pvp(),
            inspected: viewer.inspected,
            engagement: viewer.combat(now),
            foes: viewer.foes.keys().copied().collect(),
        };
        self.heroes.insert(viewer.id, viewer);
        frame
    }
}

pub fn select_target(sim: &mut Sim, region: &str, hero: i64, target: i64) {
    let now = sim.tick as i64;
    with(sim, region, |ctx| {
        ctx.battle.now = now;
        ctx.select(hero, target);
    });
}

pub fn inspect_target(sim: &mut Sim, region: &str, hero: i64, target: i64) {
    let now = sim.tick as i64;
    with(sim, region, |ctx| {
        ctx.battle.now = now;
        ctx.inspect(hero, target);
    });
}

pub fn use_skill(sim: &mut Sim, region: &str, hero: i64, slot: usize) -> bool {
    let now = sim.tick as i64;
    with(sim, region, |ctx| {
        ctx.battle.now = now;
        ctx.use_skill(hero, slot)
    })
    .unwrap_or(false)
}

pub fn use_on(sim: &mut Sim, region: &str, hero: i64, slot: usize, target: i64) -> bool {
    let now = sim.tick as i64;
    with(sim, region, |ctx| {
        ctx.battle.now = now;
        ctx.use_on(hero, slot, target)
    })
    .unwrap_or(false)
}

pub fn challenge(sim: &mut Sim, region: &str, hero: i64, target: i64) {
    let now = sim.tick as i64;
    with(sim, region, |ctx| {
        ctx.battle.now = now;
        ctx.challenge(hero, target);
    });
}

pub fn answer(sim: &mut Sim, region: &str, hero: i64, target: i64, accept: bool) {
    let now = sim.tick as i64;
    with(sim, region, |ctx| {
        ctx.battle.now = now;
        ctx.answer(hero, target, accept);
    });
}

pub fn cancel_battle(sim: &mut Sim, region: &str, id: i64) {
    with(sim, region, |ctx| {
        if let Some(mut hero) = ctx.heroes.shift_remove(&id) {
            ctx.cancel_hero(&mut hero);
            ctx.put_hero(hero);
        }
    });
}

pub fn move_hero(
    sim: &mut Sim,
    region: &str,
    hero: i64,
    goal: crate::game::models::position::WorldPosition,
    tick: i64,
) -> bool {
    with(sim, region, |ctx| ctx.move_hero(hero, goal, tick)).unwrap_or(false)
}

pub fn region_members(sim: &Sim, region: &str) -> Vec<i64> {
    let transferring: Vec<i64> = sim
        .sessions
        .values()
        .filter(|session| session.transferring)
        .map(|session| session.character_id)
        .collect();
    sim.heroes
        .keys()
        .copied()
        .filter(|id| {
            !transferring.contains(id)
                && sim
                    .world
                    .snapshot(*id)
                    .is_some_and(|snapshot| snapshot.region == region)
        })
        .collect()
}

pub fn hero_turn(sim: &mut Sim, region: &str, hero: i64, tick: i64) -> Vec<usize> {
    with(sim, region, |ctx| ctx.hero_turn(tick, hero)).unwrap_or_default()
}

pub fn monster_turns(sim: &mut Sim, region: &str, tick: i64) {
    with(sim, region, |ctx| ctx.monster_turns(tick));
}

pub fn frame_for(
    sim: &mut Sim,
    region: &str,
    id: i64,
) -> Option<crate::game::models::combat::Frame> {
    with(sim, region, |ctx| ctx.frame(id))
}

pub fn clear_events(sim: &mut Sim) {
    for battle in sim.battles.regions.values_mut() {
        battle.events.clear();
    }
}
