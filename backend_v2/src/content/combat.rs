//! Typed combat content loaded from `data/combat`.
//!
//! The port tool generates these files from MMO definitions and MMO3D item
//! data. Runtime combat reads only this catalog and the item catalog; it never
//! reads the MMO repository or the old untyped ability book.

use std::collections::BTreeMap;
use std::fs;
use std::path::Path;

use indexmap::IndexMap;
use serde::Deserialize;
use serde_json::Value;

use crate::content::ContentError;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AbilityKind {
    Attack,
    Skill,
}

#[derive(Debug, Clone, Deserialize)]
pub struct Animation {
    #[serde(default)]
    pub animate_layer: String,
    #[serde(default)]
    pub animation_id: i32,
    #[serde(default)]
    pub animation_color: i32,
    #[serde(default)]
    pub animate_on: String,
}

#[derive(Debug, Clone, Deserialize)]
pub struct AbilityDef {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub description: String,
    pub kind: AbilityKind,
    pub damage_type: String,
    #[serde(default)]
    pub targeting: String,
    pub trigger_range: i32,
    pub resolve_range: i32,
    pub cast_time_ms: i32,
    pub execution_time_ms: i32,
    pub cooldown_ms: i32,
    pub base_power: i32,
    pub attack_power_multiplier: f64,
    pub skill_power_multiplier: f64,
    #[serde(default)]
    pub icon: Option<String>,
    #[serde(default)]
    pub animation: Option<Animation>,
}

/// Tier suffix on a content key. Keys without a tier return zero.
pub fn tier_of(key: &str) -> i32 {
    key.rsplit_once("_t")
        .and_then(|(_, tier)| tier.parse().ok())
        .unwrap_or(0)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StackScope {
    PerTarget,
    PerSource,
    Independent,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StackPolicy {
    RefreshDuration,
    AddStack,
    IgnoreIfPresent,
    FromDefinition,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ConsumeTrigger {
    None,
    OnTick,
    OnAttack,
    OnWeaponSkill,
    OnAttackOrSkill,
    OnHitTaken,
    OnSkillCast,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Trigger {
    Attack,
    WeaponSkill,
    AttackOrSkill,
    SkillCast,
    Hit,
    Kill,
    HitTaken,
    Rest,
    Run,
    CombatStart,
    Equip,
}

fn default_period() -> i32 {
    100
}

fn default_stacks() -> i32 {
    1
}

#[derive(Debug, Clone, Deserialize)]
pub struct EffectDef {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub target: String,
    #[serde(default)]
    pub duration_ms: i32,
    #[serde(default)]
    pub tick_interval_ms: i32,
    #[serde(default = "default_period")]
    pub period_ms: i32,
    #[serde(default)]
    pub refresh_duration: bool,
    #[serde(default = "default_stacks")]
    pub max_stacks: i32,
    #[serde(default)]
    pub stack_scope: Option<StackScope>,
    #[serde(default)]
    pub stack_policy: Option<StackPolicy>,
    #[serde(default)]
    pub consume_trigger: Option<ConsumeTrigger>,
    #[serde(default)]
    pub tags: Vec<String>,
    #[serde(default)]
    pub icon: Option<String>,
    #[serde(default)]
    pub animation: Option<Animation>,
    #[serde(default)]
    pub hidden: bool,
    #[serde(default)]
    pub carrier: bool,
    #[serde(default)]
    pub trigger: Option<Trigger>,
    #[serde(default)]
    pub damage: Option<Value>,
    #[serde(default)]
    pub healing: Option<Value>,
    /// Structured stat modifiers per stack. Keys are `stat:phase`, for
    /// example `defense:flat` or `attack_power:final_percent`.
    #[serde(default)]
    pub values: BTreeMap<String, i32>,
}

impl EffectDef {
    pub fn scope(&self) -> StackScope {
        self.stack_scope.unwrap_or(StackScope::PerTarget)
    }

    pub fn policy(&self) -> StackPolicy {
        self.stack_policy.unwrap_or(StackPolicy::AddStack)
    }

    pub fn consume_trigger(&self) -> ConsumeTrigger {
        self.consume_trigger.unwrap_or(ConsumeTrigger::None)
    }

    pub fn is_immune_to(&self, immune_tags: &[String]) -> bool {
        self.tags
            .iter()
            .any(|tag| immune_tags.iter().any(|immune| immune == tag))
    }
}

impl MonsterDef {
    /// The short name used by boss messages and contract notices.
    pub fn seal_name(&self) -> &str {
        self.name.split(',').next().unwrap_or(&self.name).trim()
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct MonsterDef {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub glb: String,
    pub health: i32,
    pub radius: f64,
    #[serde(default)]
    pub height: f64,
    #[serde(default)]
    pub speed: Option<f64>,
    #[serde(default)]
    pub wander: Option<f64>,
    #[serde(default)]
    pub attack_chance: Option<f64>,
    #[serde(default)]
    pub element: Option<String>,
    #[serde(default)]
    pub basic: String,
    #[serde(default)]
    pub skill: String,
    #[serde(default)]
    pub skills: Vec<String>,
    #[serde(default)]
    pub reach: f64,
    #[serde(default)]
    pub windup_ms: i32,
    #[serde(default)]
    pub interval_ms: i32,
    #[serde(default)]
    pub enraged_windup_ms: i32,
    #[serde(default)]
    pub enraged_interval_ms: i32,
    #[serde(default)]
    pub ward_ms: i32,
    #[serde(default)]
    pub nova_radius: i32,
    #[serde(default)]
    pub nova_power: i32,
    #[serde(default)]
    pub nova_windup_ms: i32,
    #[serde(default)]
    pub bone_prison_ms: i32,
    #[serde(default)]
    pub attack: i32,
    #[serde(default)]
    pub defense: i32,
    #[serde(default)]
    pub magic: i32,
    #[serde(default)]
    pub combat_speed: i32,
    #[serde(default)]
    pub cooldown_reduction: i32,
    #[serde(default)]
    pub move_bonus: i32,
    #[serde(default)]
    pub regen: i32,
    #[serde(default)]
    pub innate: String,
    #[serde(default)]
    pub innate_ability: String,
    #[serde(default)]
    pub innate_tier: i32,
    #[serde(default)]
    pub area_event: String,
    #[serde(default)]
    pub on_hit: String,
    #[serde(default)]
    pub on_hit_stacks: i32,
    #[serde(default)]
    pub immune_tags: Vec<String>,
    #[serde(default)]
    pub collector: bool,
    #[serde(default)]
    pub ai: String,
    #[serde(default)]
    pub tags: Vec<String>,
}

impl MonsterDef {
    /// The ability used for the monster's ordinary attack. A weapon basic
    /// attack wins when present, otherwise the private innate attack is used.
    pub fn basic_key(&self) -> &str {
        if self.basic.is_empty() {
            &self.innate_ability
        } else {
            &self.basic
        }
    }

    pub fn delay_ticks(&self) -> i64 {
        i64::from(self.windup_ms / 10)
    }

    pub fn interval_ticks(&self) -> i64 {
        i64::from(self.interval_ms / 10)
    }

    pub fn enraged_delay_ticks(&self) -> i64 {
        i64::from(self.enraged_windup_ms / 10)
    }

    pub fn enraged_interval_ticks(&self) -> i64 {
        i64::from(self.enraged_interval_ms / 10)
    }

    pub fn nova_delay_ticks(&self) -> i64 {
        i64::from(self.nova_windup_ms / 10)
    }

    pub fn prison_ticks(&self) -> i64 {
        i64::from(self.bone_prison_ms / 10)
    }

    pub fn ward_ticks(&self) -> i64 {
        i64::from(self.ward_ms / 10)
    }
}

#[derive(Debug, Clone)]
pub struct CombatCatalog {
    abilities: IndexMap<String, AbilityDef>,
    effects: IndexMap<String, EffectDef>,
    monsters: IndexMap<String, MonsterDef>,
}

impl CombatCatalog {
    pub fn load(data_dir: impl AsRef<Path>) -> Result<Self, ContentError> {
        let directory = data_dir.as_ref().join("combat");
        let abilities: IndexMap<String, AbilityDef> =
            read(&directory.join("abilities.json"), "combat abilities")?;
        let effects: IndexMap<String, EffectDef> =
            read(&directory.join("effects.json"), "combat effects")?;
        let monsters: IndexMap<String, MonsterDef> =
            read(&directory.join("monsters.json"), "combat monsters")?;
        Ok(Self {
            abilities,
            effects,
            monsters,
        })
    }

    pub fn abilities(&self) -> &IndexMap<String, AbilityDef> {
        &self.abilities
    }

    pub fn ability(&self, id: &str) -> Option<&AbilityDef> {
        self.abilities.get(id)
    }

    pub fn effects(&self) -> &IndexMap<String, EffectDef> {
        &self.effects
    }

    pub fn effect(&self, id: &str) -> Option<&EffectDef> {
        self.effects.get(id)
    }

    pub fn monsters(&self) -> &IndexMap<String, MonsterDef> {
        &self.monsters
    }

    pub fn monster(&self, id: &str) -> Option<&MonsterDef> {
        self.monsters.get(id)
    }
}

fn read<T: for<'de> Deserialize<'de>>(path: &Path, label: &str) -> Result<T, ContentError> {
    let text = fs::read_to_string(path)?;
    serde_json::from_str(&text)
        .map_err(|error| ContentError::Json(format!("{label} {path:?}: {error}")))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;

    fn root() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
    }

    fn catalog() -> CombatCatalog {
        CombatCatalog::load(root().join("data")).unwrap()
    }

    #[test]
    fn checked_in_combat_catalog_loads() {
        let catalog = catalog();
        assert_eq!(catalog.abilities().len(), 328);
        assert_eq!(catalog.effects().len(), 156);
        assert_eq!(catalog.monsters().len(), 61);
        assert!(catalog.ability("needle_dive_t1").is_some());
        assert!(catalog.ability("black_dragon_t6").is_some());
    }

    #[test]
    fn guard_cut_rows_keep_the_mmo3d_values() {
        let catalog = catalog();
        let ability = catalog.ability("guard_cut_t1").unwrap();
        assert_eq!(ability.name, "Guard Cut T1");
        assert_eq!(ability.kind, AbilityKind::Attack);
        assert_eq!(ability.trigger_range, 2);
        assert_eq!(ability.resolve_range, 3);
        assert_eq!(ability.execution_time_ms, 350);
        assert_eq!(ability.base_power, 10);
        assert_eq!(ability.attack_power_multiplier, 1.0);

        let effect = catalog.effect("guard_cut").unwrap();
        assert_eq!(effect.name, "Guard Cut");
        assert_eq!(effect.duration_ms, 5000);
        assert_eq!(effect.max_stacks, 10);
        assert_eq!(effect.scope(), StackScope::PerSource);
        assert_eq!(effect.policy(), StackPolicy::AddStack);
        assert_eq!(effect.period_ms, 100);
        assert!(effect.refresh_duration);
    }

    #[test]
    fn passive_amulets_are_effects_not_abilities() {
        let catalog = catalog();
        for tier in 1..=6 {
            let id = format!("sunward_amulet_t{tier}");
            assert!(catalog.ability(&id).is_none());
            let effect = catalog.effect(&id).unwrap();
            assert!(effect.carrier);
            assert!(effect.hidden);
            assert_eq!(effect.trigger, Some(Trigger::SkillCast));
            assert_eq!(effect.max_stacks, 1);
        }
        assert!(catalog.effect("mossbound_ring").unwrap().carrier);
        assert!(catalog.effect("starling_ring").unwrap().carrier);
    }

    #[test]
    fn monster_rows_keep_derived_mmo3d_stats() {
        let catalog = catalog();
        let herald = catalog.monster("pyre_herald").unwrap();
        assert_eq!(herald.health, 155);
        assert_eq!(herald.windup_ms, 1350);
        assert_eq!(herald.interval_ms, 2900);
        assert_eq!(herald.basic, "kindle_t4");
        assert!(herald.skills.iter().any(|skill| skill == "firebolt_t4"));
        let bee = catalog.monster("bee").unwrap();
        assert_eq!(bee.attack, 10);
        assert_eq!(bee.defense, 10);
        assert_eq!(bee.magic, 10);
        assert_eq!(bee.innate_ability, "needle_dive_t1");
        let golem = catalog.monster("golem1").unwrap();
        assert_eq!(golem.attack, 28);
        assert_eq!(golem.defense, 61);
        assert_eq!(golem.magic, 17);
        let black_dragon = catalog.monster("black_dragon").unwrap();
        assert_eq!(black_dragon.immune_tags, ["stun", "silence", "root"]);
        assert_eq!(black_dragon.innate_ability, "black_dragon_t6");
        assert!(catalog.monster("veyl").unwrap().collector);
    }
}
