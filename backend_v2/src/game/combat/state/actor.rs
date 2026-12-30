//! Actor state for the combat domain.

use std::collections::BTreeMap;

use crate::game::combat::core::stats::{Stat, StatSheet};
use crate::game::combat::state::action::ActionState;
use crate::game::combat::state::effect::EffectSet;
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::models::movement::MovementState;
use crate::game::models::nav::Point;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ActorKind {
    Hero,
    Monster { species: String },
}

/// One combatant. Heroes and monsters share this state.
#[derive(Debug, Clone)]
pub struct Combatant {
    pub id: i64,
    pub kind: ActorKind,
    pub name: String,
    pub hp: i32,
    pub original_max_hp: i32,
    pub radius: f64,
    pub point: Option<Point>,
    pub stats: StatSheet,
    pub effects: EffectSet,
    pub action: Option<ActionState>,
    /// The windup displaced while an instant skill resolves. Java allows a
    /// zero-time non-basic skill to fire during a windup without replacing
    /// the cast, so the transient action runs in `action` and the old one is
    /// restored when its unlock event arrives.
    pub suspended_action: Option<Box<ActionState>>,
    pub target: Option<i64>,
    pub target_generation: u64,
    /// Radius at which an idle monster notices hostile heroes. The spawner
    /// fills this from the population group.
    pub aggro_radius: f64,
    /// Region, home, and leash belong to spawned monsters. Heroes move through
    /// the world service instead.
    pub region: Option<String>,
    /// Arena match this actor belongs to. The region stays `"arena"` for map
    /// navigation and presentation, while this id isolates matches.
    pub arena_match: Option<i64>,
    /// The team in a ranked match, minus one or one. Zero has no team mates.
    pub arena_team: i8,
    /// True for arena spectators. They have a world actor for frames but do
    /// not enter the match battle roster.
    pub spectating: bool,
    /// A hero standing in a safe zone. Refreshed every tick.
    pub safe: bool,
    /// True while an arena match is settled. Turns, damage, and effect timers
    /// leave the final pose intact until both sides restore.
    pub frozen: bool,
    pub home: Option<Point>,
    pub leash: f64,
    pub wander: f64,
    pub movement: Option<MovementState>,
    pub memory: Vec<MonsterMemory>,
    /// Ability keys per equipment slot. The simulation writes this from the
    /// item data when gear changes; the combat core never reads the inventory.
    pub abilities: BTreeMap<u8, String>,
    /// Item instance per equipment slot. Hero cooldowns belong to these UIDs.
    pub item_uids: BTreeMap<u8, u64>,
    pub item_cooldowns: BTreeMap<u64, u64>,
    /// Monster ability cooldowns. Heroes use item cooldowns instead.
    pub cooldowns: BTreeMap<String, u64>,
    pub gcd_until: u64,
    pub next_attack: u64,
    pub engaged_until: u64,
    pub dead: bool,
    pub message: String,
    /// Presentation and session state bridged from the old hero model while
    /// the event backend is being rolled out.
    pub inspected: Option<i64>,
    pub opponent: Option<i64>,
    /// Party id copied from the session hero. Open PvP treats members of the
    /// same party as non-hostile.
    pub party: Option<u64>,
    pub invited: bool,
    pub expires: u64,
    pub aggressive: bool,
    pub manual: bool,
    /// Recent damaging participants, independent of aggro and target switching.
    pub relic_hits: BTreeMap<i64, u64>,
    pub foes: BTreeMap<i64, u64>,
    /// Centre of the duel area while a duel runs.
    pub duel_start: Option<Point>,
    pub duel_ready: u64,
    /// Tick at which this hero forfeits for standing outside the duel area.
    /// Zero while inside.
    pub duel_leave: u64,
    /// Health to give back when the duel ends: the amount before it started,
    /// less what anyone but the opponent took since.
    pub duel_hp: Option<i32>,
    pub revive_at: u64,
    pub next_regen: u64,
    pub next_stride: u64,
    /// Next tick at which automatic pursuit may issue another chase.
    pub route: u64,
    /// Tick at which automatic pursuit first found no way to the target.
    /// Zero while it can reach the target.
    pub lost_since: u64,
    /// Where a walk was going when a dash or blink interrupted it.
    pub resume: Option<Point>,
    pub heading: (i32, i32),
    pub has_heading: bool,
    pub heading_tick: i64,
    pub pending_skill: Option<u8>,
    /// Resource node this hero is gathering, keyed by node life id.
    pub gathering: Option<i64>,
    /// Insertion rank assigned when the actor joins the combat world. Java
    /// iterates heroes and monsters in separate linked maps, and each actor's
    /// complete turn runs before the next actor starts.
    pub turn_order: u64,
}

impl Combatant {
    pub fn new_hero(id: i64, name: impl Into<String>, point: Option<Point>) -> Self {
        let mut stats = StatSheet::new();
        stats.set_base(Stat::MaxHp, 500);
        stats.set_base(Stat::AttackPower, 10);
        stats.set_base(Stat::Defense, 10);
        stats.set_base(Stat::SkillPower, 10);
        stats.set_base(Stat::CombatSpeed, 100);
        stats.set_base(Stat::CooldownReduction, 0);
        stats.set_base(Stat::MoveSpeed, 100);
        stats.set_base(Stat::BaseRegen, 1);
        stats.set_base(Stat::Lifesteal, 0);
        let mut actor = Self {
            id,
            kind: ActorKind::Hero,
            name: name.into(),
            hp: 500,
            original_max_hp: 500,
            radius: 0.4,
            point,
            stats,
            effects: EffectSet::new(),
            action: None,
            suspended_action: None,
            target: None,
            target_generation: 0,
            aggro_radius: 0.0,
            region: None,
            arena_match: None,
            arena_team: 0,
            spectating: false,
            safe: false,
            frozen: false,
            home: None,
            leash: 0.0,
            wander: 0.0,
            movement: None,
            memory: Vec::new(),
            abilities: BTreeMap::new(),
            item_uids: BTreeMap::new(),
            item_cooldowns: BTreeMap::new(),
            cooldowns: BTreeMap::new(),
            gcd_until: 0,
            next_attack: 0,
            engaged_until: 0,
            dead: false,
            message: String::new(),
            inspected: None,
            opponent: None,
            party: None,
            invited: false,
            expires: 0,
            aggressive: false,
            manual: false,
            relic_hits: BTreeMap::new(),
            foes: BTreeMap::new(),
            duel_start: None,
            duel_ready: 0,
            duel_leave: 0,
            duel_hp: None,
            revive_at: 0,
            next_regen: 0,
            next_stride: 0,
            route: 0,
            lost_since: 0,
            resume: None,
            heading: (0, 1),
            has_heading: false,
            heading_tick: 0,
            pending_skill: None,
            gathering: None,
            turn_order: 0,
        };
        actor.hp = actor.max_hp();
        actor
    }

    #[allow(clippy::too_many_arguments)] // mirrors the monster row from the content catalog.
    pub fn new_monster(
        id: i64,
        species: impl Into<String>,
        name: impl Into<String>,
        health: i32,
        radius: f64,
        point: Option<Point>,
        attack_power: i32,
        defense: i32,
        skill_power: i32,
        combat_speed: i32,
    ) -> Self {
        let mut stats = StatSheet::new();
        stats.set_base(Stat::MaxHp, health);
        stats.set_base(Stat::AttackPower, attack_power);
        stats.set_base(Stat::Defense, defense);
        stats.set_base(Stat::SkillPower, skill_power);
        stats.set_base(Stat::CombatSpeed, 100 + combat_speed);
        stats.set_base(Stat::CooldownReduction, 0);
        stats.set_base(Stat::MoveSpeed, 100);
        stats.set_base(Stat::BaseRegen, 0);
        stats.set_base(Stat::Lifesteal, 0);
        Self {
            id,
            kind: ActorKind::Monster {
                species: species.into(),
            },
            name: name.into(),
            hp: health,
            original_max_hp: health,
            radius,
            point,
            stats,
            effects: EffectSet::new(),
            action: None,
            suspended_action: None,
            target: None,
            target_generation: 0,
            aggro_radius: 0.0,
            region: None,
            arena_match: None,
            arena_team: 0,
            spectating: false,
            safe: false,
            frozen: false,
            home: None,
            leash: 0.0,
            wander: 0.0,
            movement: None,
            memory: Vec::new(),
            abilities: BTreeMap::new(),
            item_uids: BTreeMap::new(),
            item_cooldowns: BTreeMap::new(),
            cooldowns: BTreeMap::new(),
            gcd_until: 0,
            next_attack: 0,
            engaged_until: 0,
            dead: false,
            message: String::new(),
            inspected: None,
            opponent: None,
            party: None,
            invited: false,
            expires: 0,
            aggressive: false,
            manual: false,
            relic_hits: BTreeMap::new(),
            foes: BTreeMap::new(),
            duel_start: None,
            duel_ready: 0,
            duel_leave: 0,
            duel_hp: None,
            revive_at: 0,
            next_regen: 0,
            next_stride: 0,
            route: 0,
            lost_since: 0,
            resume: None,
            heading: (0, 1),
            has_heading: false,
            heading_tick: 0,
            pending_skill: None,
            gathering: None,
            turn_order: 0,
        }
    }

    /// Build a combatant from a monster row. The catalog already contains the
    /// final base attack, defense, and skill_power values, so the spawner only
    /// carries them into the shared stat sheet.
    pub fn from_monster(
        id: i64,
        definition: &crate::content::combat::MonsterDef,
        point: Option<Point>,
    ) -> Self {
        let mut actor = Self::new_monster(
            id,
            definition.id.clone(),
            definition.name.clone(),
            definition.health,
            definition.radius,
            point,
            definition.attack,
            definition.defense,
            definition.skill_power,
            definition.combat_speed,
        );
        actor
            .stats
            .set_base(Stat::CooldownReduction, definition.cooldown_reduction);
        actor
            .stats
            .set_base(Stat::MoveSpeed, 100 + definition.move_bonus);
        actor.stats.set_base(Stat::BaseRegen, definition.regen);
        let basic = definition.basic_key();
        if !basic.is_empty() {
            actor.abilities.insert(0, basic.to_string());
        }
        for (slot, key) in definition.skills.iter().enumerate() {
            let slot = u8::try_from(slot + 1).unwrap_or(u8::MAX);
            actor.abilities.insert(slot, key.clone());
        }
        if definition.ward_ms > 0 {
            actor.memory.push(MonsterMemory::Ward {
                owner: 0,
                end_tick: 0,
                seals: 0,
            });
        }
        if definition.bone_prison_ms > 0 {
            actor.memory.push(MonsterMemory::Prison {
                target: 0,
                end_tick: 0,
                seals: 0,
            });
        }
        if definition.nova_radius > 0 {
            actor.set_nova(0, false);
        }
        actor
    }

    pub fn count(&self, effect_id: &str) -> i32 {
        self.effects
            .entries()
            .iter()
            .filter(|effect| effect.effect_id == effect_id)
            .map(|effect| effect.stacks)
            .sum()
    }

    pub fn has_tag(&self, catalog: &crate::content::combat::CombatCatalog, tag: &str) -> bool {
        self.effects.entries().iter().any(|effect| {
            catalog
                .effect(&effect.effect_id)
                .is_some_and(|definition| definition.tags.iter().any(|value| value == tag))
        })
    }

    pub fn controlled(&self, catalog: &crate::content::combat::CombatCatalog) -> bool {
        self.has_tag(catalog, "stun") || self.has_tag(catalog, "prison")
    }

    /// Java's monster turn counts only these two stun effects when deciding
    /// whether to clear a pending impact.
    pub fn stunned(&self) -> bool {
        self.count("bonk_stun") + self.count("aspis_stun") > 0
    }

    pub fn rooted(&self, catalog: &crate::content::combat::CombatCatalog) -> bool {
        self.controlled(catalog) || self.has_tag(catalog, "root")
    }

    pub fn silenced(&self, catalog: &crate::content::combat::CombatCatalog) -> bool {
        self.has_tag(catalog, "silence")
    }

    pub fn is_hero(&self) -> bool {
        matches!(self.kind, ActorKind::Hero)
    }

    pub fn is_monster(&self) -> bool {
        matches!(self.kind, ActorKind::Monster { .. })
    }

    pub fn species(&self) -> Option<&str> {
        match &self.kind {
            ActorKind::Monster { species } => Some(species),
            ActorKind::Hero => None,
        }
    }

    /// True while the monster is walking back to its home point.
    pub fn returning(&self) -> bool {
        self.memory
            .iter()
            .any(|memory| matches!(memory, MonsterMemory::Returning))
    }

    pub fn set_returning(&mut self, returning: bool) {
        self.memory
            .retain(|memory| !matches!(memory, MonsterMemory::Returning));
        if returning {
            self.memory.push(MonsterMemory::Returning);
        }
    }

    /// True while the monster has no target and is healing back to full health.
    pub fn recovering(&self) -> bool {
        self.memory
            .iter()
            .any(|memory| matches!(memory, MonsterMemory::Recovering))
    }

    pub fn set_recovering(&mut self, recovering: bool) {
        self.memory
            .retain(|memory| !matches!(memory, MonsterMemory::Recovering));
        if recovering {
            self.memory.push(MonsterMemory::Recovering);
        }
    }

    pub fn retaliating(&self) -> bool {
        self.memory
            .iter()
            .any(|memory| matches!(memory, MonsterMemory::Retaliating))
    }

    pub fn set_retaliating(&mut self, retaliating: bool) {
        self.memory
            .retain(|memory| !matches!(memory, MonsterMemory::Retaliating));
        if retaliating {
            self.memory.push(MonsterMemory::Retaliating);
        }
    }

    pub fn nova_active(&self) -> bool {
        self.memory
            .iter()
            .any(|memory| matches!(memory, MonsterMemory::Nova { active: true, .. }))
    }

    pub fn ward_owner(&self) -> i64 {
        self.memory
            .iter()
            .find_map(|memory| match memory {
                MonsterMemory::Ward { owner, .. } => Some(*owner),
                _ => None,
            })
            .unwrap_or(0)
    }

    pub fn set_nova(&mut self, casts: i32, active: bool) {
        if let Some(memory) = self
            .memory
            .iter_mut()
            .find(|memory| matches!(memory, MonsterMemory::Nova { .. }))
        {
            *memory = MonsterMemory::Nova { casts, active };
        } else {
            self.memory.push(MonsterMemory::Nova { casts, active });
        }
    }

    /// Every map is open PvP outside its safe zones.
    pub fn in_open_pvp(&self) -> bool {
        self.region.is_some() && !self.safe && self.hp > 0 && !self.spectating
    }

    pub fn max_hp(&self) -> i32 {
        self.stats.resolve(Stat::MaxHp).max(1)
    }

    pub fn attack_power(&self) -> i32 {
        self.stats.resolve(Stat::AttackPower)
    }

    pub fn defense(&self) -> i32 {
        self.stats.resolve(Stat::Defense)
    }

    pub fn skill_power(&self) -> i32 {
        self.stats.resolve(Stat::SkillPower)
    }

    pub fn combat_speed(&self) -> i32 {
        self.stats.resolve(Stat::CombatSpeed).max(10)
    }

    pub fn cooldown_reduction(&self) -> i32 {
        self.stats.resolve(Stat::CooldownReduction)
    }

    pub fn move_speed(&self) -> i32 {
        self.stats.resolve(Stat::MoveSpeed).max(10)
    }

    pub fn base_regen(&self) -> i32 {
        self.stats.resolve(Stat::BaseRegen)
    }

    pub fn lifesteal(&self) -> i32 {
        self.stats.resolve(Stat::Lifesteal).max(0)
    }

    /// Clamp current health to the resolved maximum. Call after a max HP
    /// effect changes.
    pub fn refresh_maximum(&mut self) {
        self.hp = self.hp.clamp(0, self.max_hp());
    }

    pub fn alive(&self) -> bool {
        self.hp > 0
    }

    pub fn heal(&mut self, amount: i32) -> i32 {
        if amount <= 0 || self.hp <= 0 {
            return 0;
        }
        let before = self.hp;
        self.hp = (self.hp.saturating_add(amount)).min(self.max_hp());
        self.hp - before
    }

    pub fn hostile_to(&self, other: &Self) -> bool {
        self.is_hero() != other.is_hero()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hero_starts_with_base_stats_and_full_health() {
        let hero = Combatant::new_hero(1, "Tester", None);
        assert_eq!(hero.hp, 500);
        assert_eq!(hero.max_hp(), 500);
        assert_eq!(hero.attack_power(), 10);
        assert_eq!(hero.defense(), 10);
    }

    #[test]
    fn max_hp_effect_clamps_current_health() {
        let mut hero = Combatant::new_hero(1, "Tester", None);
        hero.stats.add(
            Stat::MaxHp,
            crate::game::combat::core::stats::StatPhase::Percent,
            -50,
            crate::game::combat::core::stats::ModifierSource::Effect(1),
        );
        hero.refresh_maximum();
        assert_eq!(hero.max_hp(), 250);
        assert_eq!(hero.hp, 250);
    }
}
