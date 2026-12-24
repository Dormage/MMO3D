//! Effect runtime data.
//!
//! An effect instance is one applied effect. The container keeps instances in
//! insertion order and assigns a monotonic order number so purge and shield
//! rules can walk effects in the order they entered the actor.

use std::collections::BTreeMap;

use crate::content::combat::{ConsumeTrigger, EffectDef, StackPolicy, StackScope};

pub type EffectId = u64;

/// Why an effect left its container.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EffectRemoval {
    Purged,
    Replaced,
    Unequipped,
    Depleted,
    Expired,
    Cleansed,
}

/// One applied effect.
#[derive(Debug, Clone)]
pub struct EffectInstance {
    pub id: EffectId,
    pub effect_id: String,
    pub source: i64,
    /// Source id as the Java wire stores it: heroes positive, monsters
    /// negative. Mechanics keep the absolute actor id in `source`.
    pub wire_source: i64,
    pub target: i64,
    pub tier: i32,
    /// Remaining stacks. A shield uses this as its remaining absorb amount.
    pub stacks: i32,
    /// Cumulative damage absorbed by a shield.
    pub absorbed: i32,
    pub applied_tick: u64,
    /// Absolute tick when the effect expires. Zero means it does not expire.
    pub expires_tick: u64,
    /// Absolute tick when the effect next ticks. Zero means it does not tick.
    pub next_tick: u64,
    pub period_ticks: u64,
    /// Whether this instance is shared per target or separate per source.
    pub scope: StackScope,
    /// Order number used by purge and shield walk rules.
    pub order: u64,
    pub tags: Vec<String>,
    pub values: BTreeMap<String, i32>,
    pub hidden: bool,
    pub carrier: bool,
    pub consume_trigger: ConsumeTrigger,
    pub shield: bool,
}

impl EffectInstance {
    pub fn is_expired(&self, now: u64) -> bool {
        self.expires_tick != 0 && self.expires_tick <= now
    }

    pub fn has_tag(&self, tag: &str) -> bool {
        self.tags.iter().any(|value| value == tag)
    }

    pub fn is_shield(&self) -> bool {
        self.shield
    }

    pub fn value(&self, key: &str) -> i32 {
        self.values.get(key).copied().unwrap_or(0)
    }
}

/// The incoming effect before it enters a container.
#[derive(Debug, Clone)]
pub struct EffectApply {
    pub effect_id: String,
    pub source: i64,
    pub wire_source: i64,
    pub target: i64,
    pub tier: i32,
    pub stacks: i32,
    pub duration_ticks: u64,
    pub period_ticks: u64,
    /// Ability-specific duration. None uses the behavior default.
    pub duration_override: Option<u64>,
    /// Ability-specific tick interval. None uses the behavior default.
    pub period_override: Option<u64>,
    pub max_stacks: i32,
    pub scope: StackScope,
    pub policy: StackPolicy,
    pub tags: Vec<String>,
    pub values: BTreeMap<String, i32>,
    pub hidden: bool,
    pub carrier: bool,
    pub consume_trigger: ConsumeTrigger,
    pub shield: bool,
}

impl EffectApply {
    /// Build a request from catalog metadata. Behavior supplies the stack
    /// policy, scope, caps, consume trigger, duration, and tick interval when
    /// the request reaches the effect handler.
    pub fn from_definition(
        definition: &EffectDef,
        source: i64,
        target: i64,
        tier: i32,
        stacks: i32,
    ) -> Self {
        Self {
            effect_id: definition.id.clone(),
            source,
            wire_source: 0,
            target,
            tier,
            stacks: stacks.max(1),
            duration_ticks: 0,
            period_ticks: 0,
            duration_override: None,
            period_override: None,
            max_stacks: 0,
            scope: StackScope::PerSource,
            policy: StackPolicy::RefreshDuration,
            tags: definition.tags.clone(),
            values: BTreeMap::new(),
            hidden: definition.hidden,
            carrier: definition.carrier,
            consume_trigger: ConsumeTrigger::None,
            shield: false,
        }
    }

    /// Use an explicit policy supplied by a behavior file.
    pub fn with_policy(mut self, policy: StackPolicy) -> Self {
        self.policy = policy;
        self
    }

    pub fn with_value(mut self, key: impl Into<String>, value: i32) -> Self {
        self.values.insert(key.into(), value);
        self
    }

    pub fn with_values(mut self, values: impl IntoIterator<Item = (String, i32)>) -> Self {
        self.values.extend(values);
        self
    }

    pub fn with_duration_ticks(mut self, ticks: u64) -> Self {
        self.duration_override = Some(ticks);
        self
    }

    pub fn with_period_ticks(mut self, ticks: u64) -> Self {
        self.period_override = Some(ticks);
        self
    }

    pub fn value(&self, key: &str) -> i32 {
        self.values.get(key).copied().unwrap_or(0)
    }

    /// Fallback used by an event builder when the catalog has no definition.
    /// The effect handler rejects the request later with a clear log line.
    pub fn unresolved(
        effect_id: impl Into<String>,
        source: i64,
        target: i64,
        tier: i32,
        stacks: i32,
    ) -> Self {
        Self {
            effect_id: effect_id.into(),
            source,
            wire_source: 0,
            target,
            tier,
            stacks: stacks.max(1),
            duration_ticks: 0,
            period_ticks: 0,
            duration_override: None,
            period_override: None,
            max_stacks: 0,
            scope: StackScope::PerSource,
            policy: StackPolicy::RefreshDuration,
            tags: Vec::new(),
            values: BTreeMap::new(),
            hidden: false,
            carrier: false,
            consume_trigger: ConsumeTrigger::None,
            shield: false,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ApplyOutcome {
    Added(EffectId),
    Refreshed(EffectId),
    Stacked(EffectId),
    Ignored(EffectId),
}

impl ApplyOutcome {
    pub fn id(self) -> EffectId {
        match self {
            Self::Added(id) | Self::Refreshed(id) | Self::Stacked(id) | Self::Ignored(id) => id,
        }
    }
}

/// All active effects on one actor.
#[derive(Debug, Clone, Default)]
pub struct EffectSet {
    entries: Vec<EffectInstance>,
    next_order: u64,
}

impl EffectSet {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn entries(&self) -> &[EffectInstance] {
        &self.entries
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn get(&self, id: EffectId) -> Option<&EffectInstance> {
        self.entries.iter().find(|effect| effect.id == id)
    }

    pub fn get_mut(&mut self, id: EffectId) -> Option<&mut EffectInstance> {
        self.entries.iter_mut().find(|effect| effect.id == id)
    }

    pub fn find_by_key(&self, effect_id: &str) -> Option<&EffectInstance> {
        self.entries
            .iter()
            .find(|effect| effect.effect_id == effect_id)
    }

    pub fn find_by_source_and_key(&self, source: i64, effect_id: &str) -> Option<&EffectInstance> {
        self.entries
            .iter()
            .find(|effect| effect.source == source && effect.effect_id == effect_id)
    }

    pub fn remove(&mut self, id: EffectId) -> Option<EffectInstance> {
        let index = self.entries.iter().position(|effect| effect.id == id)?;
        Some(self.entries.remove(index))
    }

    pub fn remove_by_key(&mut self, effect_id: &str) -> Vec<EffectInstance> {
        self.remove_where(|effect| effect.effect_id == effect_id)
    }

    pub fn remove_by_tag(&mut self, tag: &str) -> Vec<EffectInstance> {
        self.remove_where(|effect| effect.has_tag(tag))
    }

    pub fn remove_where(
        &mut self,
        mut predicate: impl FnMut(&EffectInstance) -> bool,
    ) -> Vec<EffectInstance> {
        let mut removed = Vec::new();
        let mut index = 0;
        while index < self.entries.len() {
            if predicate(&self.entries[index]) {
                removed.push(self.entries.remove(index));
            } else {
                index += 1;
            }
        }
        removed
    }

    pub fn clear(&mut self) -> Vec<EffectInstance> {
        std::mem::take(&mut self.entries)
    }

    /// Remove and return the effect with the oldest order that matches.
    pub fn remove_first_where(
        &mut self,
        mut predicate: impl FnMut(&EffectInstance) -> bool,
    ) -> Option<EffectInstance> {
        let index = self
            .entries
            .iter()
            .enumerate()
            .filter(|(_, effect)| predicate(effect))
            .min_by_key(|(_, effect)| effect.order)
            .map(|(index, _)| index)?;
        Some(self.entries.remove(index))
    }

    pub fn total_shield(&self) -> i32 {
        self.entries
            .iter()
            .filter(|effect| effect.is_shield())
            .map(|effect| effect.stacks.max(0))
            .sum()
    }

    /// Walk shields in effect order and remove absorbed damage from their
    /// stacks. Fully absorbed shields leave the set immediately. The returned
    /// instances let the caller run `onExpire` before broadcasting removal.
    pub fn absorb_shield_damage(&mut self, mut damage: i32) -> (i32, Vec<EffectInstance>) {
        let mut depleted = Vec::new();
        if damage <= 0 {
            return (0, depleted);
        }
        loop {
            let next = self
                .entries
                .iter()
                .enumerate()
                .filter(|(_, effect)| effect.is_shield() && effect.stacks > 0)
                .min_by_key(|(_, effect)| effect.order)
                .map(|(index, _)| index);
            let Some(index) = next else {
                break;
            };
            let shield = self.entries[index].stacks;
            let absorbed = shield.min(damage);
            self.entries[index].absorbed += absorbed;
            damage -= absorbed;
            if absorbed == shield {
                // Java runs onExpire before removing a shield, so the
                // final absorbing hit still sees the pre-hit stack count.
                let effect = self.entries.remove(index);
                depleted.push(effect);
            } else {
                self.entries[index].stacks = shield - absorbed;
            }
            if damage == 0 {
                break;
            }
        }
        (damage, depleted)
    }

    /// Apply an incoming effect using the Java merge rules.
    pub fn apply(
        &mut self,
        incoming: EffectApply,
        now: u64,
        next_id: &mut EffectId,
    ) -> ApplyOutcome {
        let existing = match incoming.scope {
            StackScope::Independent => None,
            StackScope::PerSource => self.entries.iter().position(|effect| {
                effect.effect_id == incoming.effect_id && effect.source == incoming.source
            }),
            StackScope::PerTarget => self
                .entries
                .iter()
                .position(|effect| effect.effect_id == incoming.effect_id),
        };

        if let Some(index) = existing {
            let effect = &mut self.entries[index];
            if matches!(incoming.policy, StackPolicy::IgnoreIfPresent) {
                return ApplyOutcome::Ignored(effect.id);
            }
            if incoming.duration_ticks > 0 {
                effect.expires_tick = now + incoming.duration_ticks;
            } else {
                effect.expires_tick = 0;
            }
            if matches!(incoming.policy, StackPolicy::AddStack) {
                let cap = if incoming.max_stacks <= 0 {
                    i32::MAX
                } else {
                    incoming.max_stacks
                };
                effect.stacks = effect.stacks.saturating_add(incoming.stacks).min(cap);
            }
            return if matches!(incoming.policy, StackPolicy::AddStack) {
                ApplyOutcome::Stacked(effect.id)
            } else {
                ApplyOutcome::Refreshed(effect.id)
            };
        }

        let id = *next_id;
        *next_id += 1;
        self.next_order += 1;
        let expires_tick = if incoming.duration_ticks > 0 {
            now + incoming.duration_ticks
        } else {
            0
        };
        let next_tick = if incoming.period_ticks > 0 {
            now + incoming.period_ticks
        } else {
            0
        };
        self.entries.push(EffectInstance {
            id,
            effect_id: incoming.effect_id,
            source: incoming.source,
            wire_source: incoming.wire_source,
            target: incoming.target,
            tier: incoming.tier,
            stacks: incoming.stacks.max(1),
            absorbed: 0,
            applied_tick: now,
            expires_tick,
            next_tick,
            period_ticks: incoming.period_ticks,
            scope: incoming.scope,
            order: self.next_order,
            tags: incoming.tags,
            values: incoming.values,
            hidden: incoming.hidden,
            carrier: incoming.carrier,
            consume_trigger: incoming.consume_trigger,
            shield: incoming.shield,
        });
        ApplyOutcome::Added(id)
    }

    /// Effects whose tick deadline is due at or before `now`.
    pub fn due_ticks(&self, now: u64) -> Vec<EffectId> {
        self.entries
            .iter()
            .filter(|effect| {
                effect.next_tick != 0
                    && effect.next_tick <= now
                    && (effect.expires_tick == 0 || effect.next_tick <= effect.expires_tick)
            })
            .map(|effect| effect.id)
            .collect()
    }

    /// Effects whose expiry deadline is due at or before `now`.
    pub fn due_expiries(&self, now: u64) -> Vec<EffectId> {
        self.entries
            .iter()
            .filter(|effect| effect.expires_tick != 0 && effect.expires_tick <= now)
            .map(|effect| effect.id)
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn apply(id: &str, source: i64, stacks: i32, duration: u64) -> EffectApply {
        EffectApply {
            effect_id: id.to_string(),
            source,
            wire_source: source,
            target: 2,
            tier: 1,
            stacks,
            duration_ticks: duration,
            period_ticks: 10,
            duration_override: None,
            period_override: None,
            max_stacks: 10,
            scope: StackScope::PerSource,
            policy: StackPolicy::AddStack,
            tags: vec!["debuff".to_string()],
            values: BTreeMap::new(),
            hidden: false,
            carrier: false,
            consume_trigger: ConsumeTrigger::None,
            shield: false,
        }
    }

    #[test]
    fn per_source_effects_keep_one_entry_per_source() {
        let mut set = EffectSet::new();
        let mut next = 1;
        set.apply(apply("bleed", 10, 2, 50), 100, &mut next);
        set.apply(apply("bleed", 11, 1, 50), 100, &mut next);
        set.apply(apply("bleed", 10, 3, 50), 200, &mut next);

        assert_eq!(set.len(), 2);
        let first = set
            .find_by_source_and_key(10, "bleed")
            .expect("source effect");
        assert_eq!(first.stacks, 5);
        assert_eq!(first.expires_tick, 250);
        assert_eq!(first.order, 1);
        assert_eq!(next, 3);
    }

    #[test]
    fn reapplication_keeps_the_existing_tier() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut first = apply("timed_block", 10, 1, 50);
        first.tier = 2;
        set.apply(first, 100, &mut next);
        let mut second = apply("timed_block", 10, 1, 50);
        second.tier = 1;
        set.apply(second, 140, &mut next);

        let effect = set.find_by_source_and_key(10, "timed_block").unwrap();
        assert_eq!(effect.stacks, 2);
        assert_eq!(effect.tier, 2);
        assert_eq!(effect.expires_tick, 190);
    }

    #[test]
    fn first_application_is_not_capped() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut incoming = apply("poison_stack", 10, 80, 50);
        incoming.max_stacks = 10;

        set.apply(incoming, 100, &mut next);
        let effect = set.find_by_source_and_key(10, "poison_stack").unwrap();
        assert_eq!(effect.stacks, 80);
    }

    #[test]
    fn reapplication_caps_the_merged_stacks() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut incoming = apply("poison_stack", 10, 8, 50);
        incoming.max_stacks = 10;
        set.apply(incoming.clone(), 100, &mut next);
        incoming.stacks = 5;
        set.apply(incoming, 100, &mut next);

        let effect = set.find_by_source_and_key(10, "poison_stack").unwrap();
        assert_eq!(effect.stacks, 10);
        assert_eq!(set.len(), 1);
    }

    #[test]
    fn expired_per_source_effect_is_not_replaced_before_merge() {
        let mut set = EffectSet::new();
        let mut next = 1;
        set.apply(apply("bleed", 10, 2, 10), 100, &mut next);
        set.apply(apply("bleed", 10, 1, 10), 110, &mut next);

        let effect = set.find_by_source_and_key(10, "bleed").unwrap();
        assert_eq!(set.len(), 1);
        assert_eq!(effect.stacks, 3);
        assert_eq!(effect.order, 1);
    }

    #[test]
    fn per_target_effect_with_ignore_policy_keeps_original() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut incoming = apply("sunward", 10, 1, 0);
        incoming.scope = StackScope::PerTarget;
        incoming.policy = StackPolicy::IgnoreIfPresent;
        set.apply(incoming.clone(), 100, &mut next);
        incoming.source = 11;
        set.apply(incoming, 200, &mut next);

        assert_eq!(set.len(), 1);
        let effect = set.find_by_key("sunward").expect("effect");
        assert_eq!(effect.source, 10);
    }

    #[test]
    fn independent_effects_stack_as_separate_instances() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut incoming = apply("guard_cut", 10, 1, 50);
        incoming.scope = StackScope::Independent;
        set.apply(incoming.clone(), 100, &mut next);
        set.apply(incoming, 100, &mut next);

        assert_eq!(set.len(), 2);
        assert_eq!(set.due_ticks(110).len(), 2);
    }

    #[test]
    fn shields_absorb_in_order_and_remove_depleted_entries() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut small = apply("patch_up_shield", 2, 10, 50);
        small.scope = StackScope::PerTarget;
        small.shield = true;
        set.apply(small, 100, &mut next);
        let mut big = apply("tower_bubble", 2, 20, 50);
        big.scope = StackScope::PerTarget;
        big.shield = true;
        set.apply(big, 100, &mut next);

        let (remaining, depleted) = set.absorb_shield_damage(5);
        assert_eq!(remaining, 0);
        assert!(depleted.is_empty());
        assert_eq!(set.get(1).expect("first").stacks, 5);
        let (remaining, depleted) = set.absorb_shield_damage(10);
        assert_eq!(remaining, 0);
        assert_eq!(depleted.len(), 1);
        assert_eq!(depleted[0].id, 1);
        assert_eq!(set.get(2).expect("second").stacks, 15);
        let (remaining, depleted) = set.absorb_shield_damage(30);
        assert_eq!(remaining, 15);
        assert_eq!(depleted.len(), 1);
        assert!(set.is_empty());
    }

    #[test]
    fn expiry_and_tick_queries_use_inclusive_deadlines() {
        let mut set = EffectSet::new();
        let mut next = 1;
        let mut incoming = apply("bleed", 10, 1, 50);
        incoming.period_ticks = 10;
        set.apply(incoming, 100, &mut next);

        assert!(set.due_ticks(109).is_empty());
        assert_eq!(set.due_ticks(110), vec![1]);
        assert!(set.due_expiries(149).is_empty());
        assert_eq!(set.due_expiries(150), vec![1]);
    }
}
