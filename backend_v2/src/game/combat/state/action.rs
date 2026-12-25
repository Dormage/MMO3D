//! Action and damage request data.

use std::collections::{BTreeMap, BTreeSet};

use super::effect::EffectId;

pub type ActionId = u64;

/// Where an action came from.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ActionSource {
    /// A gear item in an equipment slot. Slot 0 is the basic attack.
    Equipment { slot: u8 },
    /// A monster action.
    Monster,
    /// A delayed automatic attack.
    AutoAttack,
    /// An admin or scenario action.
    Admin,
}

/// A running action. The simulation keeps one of these per acting entity.
#[derive(Debug, Clone)]
pub struct ActionState {
    pub id: ActionId,
    pub actor: i64,
    pub source: ActionSource,
    pub slot: u8,
    pub ability_key: String,
    pub tier: i32,
    pub target: Option<i64>,
    pub target_generation: u64,
    pub started_tick: u64,
    pub commit_tick: u64,
    pub resolve_tick: u64,
    pub end_tick: u64,
    pub committed: bool,
    pub resolved: bool,
    pub interrupted: bool,
    pub area: bool,
    pub hits: i32,
    /// Health fraction per target before the first hit of this action.
    pub fractions: BTreeMap<i64, f64>,
    /// Targets whose after-hit hook was skipped at resolve time.
    pub skip_after_hit: BTreeSet<i64>,
}

impl ActionState {
    #[allow(clippy::too_many_arguments)] // one field per timing value; callers build these from event data.
    pub fn new(
        id: ActionId,
        actor: i64,
        source: ActionSource,
        slot: u8,
        ability_key: String,
        tier: i32,
        target: Option<i64>,
        target_generation: u64,
        started_tick: u64,
        commit_tick: u64,
        resolve_tick: u64,
        end_tick: u64,
    ) -> Self {
        Self {
            id,
            actor,
            source,
            slot,
            ability_key,
            tier,
            target,
            target_generation,
            started_tick,
            commit_tick,
            resolve_tick,
            end_tick,
            committed: false,
            resolved: false,
            interrupted: false,
            area: false,
            hits: 0,
            fractions: BTreeMap::new(),
            skip_after_hit: BTreeSet::new(),
        }
    }
}

/// A damage request before the generic pipeline runs.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DamageType {
    Physical,
    Magical,
}

/// What the generic pipeline skips.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mitigation {
    /// Run every stage.
    Normal,
    /// Skip shields and defense, keep early cuts.
    Piercing,
    /// Skip every mitigation stage.
    Direct,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DamageOrigin {
    Ability {
        action_id: ActionId,
        key: String,
        hit: i32,
    },
    Effect {
        instance: EffectId,
    },
    Passive,
    Environment,
}

/// A request to remove health. Abilities build this value; the handler and
/// effect hooks apply it.
#[derive(Debug, Clone)]
pub struct DamageSpec {
    pub base: i32,
    pub attack_multiplier: f64,
    pub skill_multiplier: f64,
    /// Damage before it is split among targets. Ability files leave this at
    /// zero. Fixed and direct requests set it to their amount.
    pub raw: i32,
    /// Current damage amount after the pipeline has computed it. Ability files
    /// leave this at zero.
    pub amount: i32,
    /// Flat bonus applied after the base formula.
    pub flat_bonus: i32,
    /// Percentage applied after the base formula. 100 leaves the value alone.
    pub multiplier_percent: i32,
    /// Percentage added to the first hit only.
    pub bonus_percent: i32,
    /// Outgoing damage bonus computed from consumed effects.
    pub outgoing_bonus_percent: i32,
    /// Incoming damage reduction computed from the consumed timed block.
    pub incoming_reduction_percent: i32,
    /// Optional gap scale for polearms and charges.
    pub gap_scale: Option<f64>,
    pub damage_type: DamageType,
    pub mitigation: Mitigation,
    pub origin: DamageOrigin,
    pub hit: i32,
    pub total_hits: i32,
    pub final_request: bool,
    /// Java `DamageRequest.triggersAttackPassives`. Trident sets this only
    /// on its first hit so the amulet bonus runs once per auto attack.
    pub triggers_attack_passives: bool,
    pub slot: u8,
    pub lifesteal: bool,
    pub leech_percent: i32,
    /// Damage cannot take the target below this health value.
    pub hp_floor: Option<i32>,
    /// Discard the whole request instead of clamping it to `hp_floor`.
    pub discard_at_floor: bool,
    /// Captured before damage so shields removed by the first hit do not
    /// change the after-hit decision.
    pub skip_after_hit: bool,
    /// Java `ApplyDamageToEntityEvent` with `DamageSourceType.DOT_EFFECT`.
    /// Such a hit does not consume `timed_block` and does not engage combat.
    pub dot_source: bool,
    /// Java `SkillDamageRequestedEvent` skips the timed block reduction. The
    /// effect is still consumed by the target hit-taken pass afterwards.
    pub skip_timed_block: bool,
    /// Later hits queued by the damage handler after this request finishes.
    pub pending_hits: Vec<DamageSpec>,
    pub tags: Vec<String>,
}

impl DamageSpec {
    pub fn attack(base: i32, attack_multiplier: f64, skill_multiplier: f64) -> Self {
        Self {
            base,
            attack_multiplier,
            skill_multiplier,
            raw: 0,
            amount: 0,
            flat_bonus: 0,
            multiplier_percent: 100,
            bonus_percent: 0,
            outgoing_bonus_percent: 0,
            incoming_reduction_percent: 0,
            gap_scale: None,
            damage_type: DamageType::Physical,
            mitigation: Mitigation::Normal,
            origin: DamageOrigin::Passive,
            hit: 1,
            total_hits: 1,
            final_request: true,
            triggers_attack_passives: true,
            slot: 0,
            lifesteal: false,
            leech_percent: 0,
            hp_floor: None,
            discard_at_floor: false,
            skip_after_hit: false,
            dot_source: false,
            skip_timed_block: false,
            pending_hits: Vec::new(),
            tags: Vec::new(),
        }
    }

    /// A fixed amount that does not use attack or skill_power.
    pub fn fixed(amount: i32) -> Self {
        let mut spec = Self::attack(amount, 0.0, 0.0);
        spec.raw = amount;
        spec
    }

    pub fn magical(mut self) -> Self {
        self.damage_type = DamageType::Magical;
        self
    }

    pub fn piercing(mut self) -> Self {
        self.mitigation = Mitigation::Piercing;
        self
    }

    pub fn direct(mut self) -> Self {
        self.mitigation = Mitigation::Direct;
        self
    }

    pub fn dot_source(mut self) -> Self {
        self.dot_source = true;
        self
    }

    pub fn from_action(mut self, action_id: ActionId, key: impl Into<String>) -> Self {
        self.origin = DamageOrigin::Ability {
            action_id,
            key: key.into(),
            hit: self.hit,
        };
        self
    }

    pub fn from_effect(mut self, instance: EffectId) -> Self {
        self.origin = DamageOrigin::Effect { instance };
        self
    }

    /// Mark this request as a passive bonus. Ability and effect event builders
    /// leave a passive request's origin alone.
    pub fn passive(mut self) -> Self {
        self.origin = DamageOrigin::Passive;
        if !self.tags.iter().any(|tag| tag == "passive") {
            self.tags.push("passive".to_string());
        }
        self
    }

    /// Java's `direct` damage test: an ability hit that is not a bonus, DOT,
    /// follow-up, or passive request.
    pub fn is_direct(&self) -> bool {
        matches!(self.origin, DamageOrigin::Ability { .. })
            && !self
                .tags
                .iter()
                .any(|tag| tag == "bonus" || tag == "dot" || tag == "followup" || tag == "passive")
    }

    pub fn is_passive(&self) -> bool {
        self.tags.iter().any(|tag| tag == "passive")
    }

    pub fn with_hits(mut self, hit: i32, total_hits: i32) -> Self {
        self.hit = hit;
        self.total_hits = total_hits;
        self
    }

    pub fn with_final_request(mut self, final_request: bool) -> Self {
        self.final_request = final_request;
        self
    }

    pub fn bonus_percent(mut self, percent: i32) -> Self {
        self.bonus_percent += percent;
        self
    }

    pub fn flat_bonus(mut self, amount: i32) -> Self {
        self.flat_bonus += amount;
        self
    }

    pub fn multiplier_percent(mut self, percent: i32) -> Self {
        self.multiplier_percent = self.multiplier_percent * percent / 100;
        self
    }

    pub fn gap_scale(mut self, gap: f64) -> Self {
        self.gap_scale = Some(gap);
        self
    }

    pub fn leeching(mut self, percent: i32) -> Self {
        self.lifesteal = true;
        self.leech_percent = percent;
        self
    }

    pub fn tagged(mut self, tag: impl Into<String>) -> Self {
        self.tags.push(tag.into());
        self
    }
}

/// Result of one hit. `AfterHit` and `OnKill` receive this value.
#[derive(Debug, Clone)]
pub struct HitReport {
    pub action_id: ActionId,
    pub ability_key: String,
    pub target: i64,
    pub hit: i32,
    pub total_hits: i32,
    pub damage: i32,
    pub hp_before: i32,
    pub hp_after: i32,
    /// Target health fraction before the first hit of the action.
    pub fraction_before_first: f64,
    pub skip_after_hit: bool,
}

/// Which ability hook a per-tier event is running.
#[derive(Debug, Clone)]
pub enum AbilityPhase {
    BeforeResolve,
    Resolve,
    AfterHit(HitReport),
    OnKill(HitReport),
    AfterUse,
}
