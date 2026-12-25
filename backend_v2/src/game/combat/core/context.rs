//! Read-only contexts passed to ability and effect plugins.
//!
//! A plugin reads state and returns events. It never receives a mutable
//! reference to the world, a database handle, or a network session.

use crate::content::combat::{AbilityDef, CombatCatalog, EffectDef, MonsterDef};
use crate::events::combat::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::events::movement::MovementEvent;
use crate::game::combat::core::geometry::in_range_of;
use crate::game::combat::state::action::{ActionId, ActionState, DamageOrigin, DamageSpec};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::{EffectApply, EffectId, EffectInstance, EffectRemoval};
use crate::game::combat::state::world::CombatWorld;
use crate::game::models::nav::Point;
use crate::game::services::world::World;

/// A plugin can read these values and return events from the methods below.
#[derive(Clone, Copy)]
pub struct AbilityCtx<'a> {
    pub world: &'a CombatWorld,
    pub navigation: &'a World,
    pub catalog: &'a CombatCatalog,
    pub actor: i64,
    pub target: Option<i64>,
    pub action_id: ActionId,
    pub ability_key: &'a str,
    pub tier: i32,
    pub slot: u8,
    pub now: u64,
    /// Nova share count while a monster resolves one incoming target.
    pub incoming: Option<i32>,
}

/// Validation uses the same read-only view. The alias keeps the trait
/// signatures readable.
pub type AbilityView<'a> = AbilityCtx<'a>;

impl<'a> AbilityCtx<'a> {
    pub fn actor(&self) -> Option<&'a Combatant> {
        self.world.actor(self.actor)
    }

    pub fn target(&self) -> Option<&'a Combatant> {
        self.target.and_then(|target| self.world.actor(target))
    }

    pub fn action(&self) -> Option<&'a ActionState> {
        self.actor().and_then(|actor| actor.action.as_ref())
    }

    pub fn definition(&self) -> Option<&'a AbilityDef> {
        self.catalog.ability(self.ability_key)
    }

    pub fn target_fraction(&self) -> f64 {
        self.target().map_or(0.0, |target| {
            if target.max_hp() > 0 {
                target.hp as f64 / target.max_hp() as f64
            } else {
                0.0
            }
        })
    }

    pub fn hostile(&self) -> bool {
        self.target
            .is_some_and(|target| self.world.hostile(self.actor, target))
    }

    pub fn monster(&self) -> Option<&'a MonsterDef> {
        self.actor().and_then(|actor| {
            actor
                .species()
                .and_then(|species| self.catalog.monster(species))
        })
    }

    pub fn monster_nova(&self) -> bool {
        self.actor().is_some_and(|actor| {
            actor.memory.iter().any(|memory| {
                matches!(
                    memory,
                    crate::game::combat::state::monster::MonsterMemory::Nova { active: true, .. }
                )
            })
        })
    }

    pub fn position_of(&self, id: i64) -> Option<Point> {
        let actor = self.world.actor(id)?;
        crate::game::combat::monsters::live_position(self.navigation, actor)
    }

    fn segment_clear(&self, from: i64, to: i64) -> bool {
        let (Some(from), Some(to)) = (self.world.actor(from), self.world.actor(to)) else {
            return false;
        };
        crate::game::combat::monsters::line_of_sight(self.navigation, from, to)
    }

    pub fn in_range(&self, range: f64) -> bool {
        let Some(actor) = self.actor() else {
            return false;
        };
        let Some(target) = self.target() else {
            return false;
        };
        let (Some(actor_point), Some(target_point)) =
            (self.position_of(actor.id), self.position_of(target.id))
        else {
            return false;
        };
        let monster = if actor.is_monster() {
            Some(actor)
        } else if target.is_monster() {
            Some(target)
        } else {
            None
        };
        if let Some(monster) = monster
            && monster.hp <= 0
        {
            return false;
        }
        let radius = if actor.is_monster() {
            actor.radius
        } else {
            target.radius
        };
        in_range_of(Some(actor_point), Some(target_point), radius, range)
            && self.segment_clear(actor.id, target.id)
    }

    /// Hostile actors inside a monster's attack radius. The old runtime adds
    /// the monster body radius to its reach for every target.
    pub fn monster_targets(&self, range: f64) -> Vec<i64> {
        let Some(actor) = self.actor() else {
            return Vec::new();
        };
        if !actor.is_monster() || actor.hp <= 0 {
            return Vec::new();
        }
        let Some(actor_point) = self.position_of(actor.id) else {
            return Vec::new();
        };
        self.world
            .actors
            .values()
            .filter(|target| {
                target.id != actor.id
                    && target.is_hero()
                    && target.hp > 0
                    && !target.dead
                    && in_range_of(
                        Some(actor_point),
                        self.position_of(target.id),
                        actor.radius,
                        range,
                    )
                    && self.segment_clear(actor.id, target.id)
            })
            .map(|target| target.id)
            .collect()
    }

    pub fn damage(&self, spec: DamageSpec) -> Event {
        let target = self.target.unwrap_or(0);
        self.damage_to(target, spec)
    }

    pub fn damage_to(&self, target: i64, mut spec: DamageSpec) -> Event {
        spec.slot = self.slot;
        if !spec.is_passive() && matches!(spec.origin, DamageOrigin::Passive) {
            spec.origin = DamageOrigin::Ability {
                action_id: self.action_id,
                key: self.ability_key.to_string(),
                hit: spec.hit,
            };
        }
        Event::Combat(CombatEvent::DamageRequested {
            source: self.actor,
            target,
            spec,
        })
    }

    pub fn heal(&self, amount: i32) -> Event {
        let target = self.target.unwrap_or(self.actor);
        self.heal_to(target, amount)
    }

    pub fn heal_to(&self, target: i64, amount: i32) -> Event {
        Event::Combat(CombatEvent::HealRequested {
            source: self.actor,
            target,
            amount,
            origin: DamageOrigin::Ability {
                action_id: self.action_id,
                key: self.ability_key.to_string(),
                hit: 0,
            },
        })
    }

    /// Apply an effect to the action target, or to the actor when the action
    /// has no target.
    pub fn apply_effect(&self, effect_id: &str, tier: i32) -> Event {
        let target = self.target.unwrap_or(self.actor);
        self.apply_effect_to(target, effect_id, tier, 1)
    }

    pub fn apply_effect_self(&self, effect_id: &str, tier: i32) -> Event {
        self.apply_effect_to(self.actor, effect_id, tier, 1)
    }

    pub fn apply_effect_to(&self, target: i64, effect_id: &str, tier: i32, stacks: i32) -> Event {
        effect_apply_event(self.catalog, self.actor, target, effect_id, tier, stacks)
    }

    pub fn apply_effect_values_to(
        &self,
        target: i64,
        effect_id: &str,
        tier: i32,
        stacks: i32,
        values: &[(&str, i32)],
    ) -> Event {
        let apply = match self.catalog.effect(effect_id) {
            Some(definition) => {
                EffectApply::from_definition(definition, self.actor, target, tier, stacks)
                    .with_values(
                        values
                            .iter()
                            .map(|(key, value)| ((*key).to_string(), *value)),
                    )
            }
            None => EffectApply::unresolved(effect_id, self.actor, target, tier, stacks),
        };
        Event::Combat(CombatEvent::EffectApplyRequested { apply })
    }

    pub fn apply_effect_with_duration_to(
        &self,
        target: i64,
        effect_id: &str,
        tier: i32,
        stacks: i32,
        duration_ticks: u64,
    ) -> Event {
        let apply = match self.catalog.effect(effect_id) {
            Some(definition) => {
                EffectApply::from_definition(definition, self.actor, target, tier, stacks)
                    .with_duration_ticks(duration_ticks)
            }
            None => EffectApply::unresolved(effect_id, self.actor, target, tier, stacks),
        };
        Event::Combat(CombatEvent::EffectApplyRequested { apply })
    }

    pub fn apply_effect_with_duration_self(
        &self,
        effect_id: &str,
        tier: i32,
        stacks: i32,
        duration_ticks: u64,
    ) -> Event {
        self.apply_effect_with_duration_to(self.actor, effect_id, tier, stacks, duration_ticks)
    }

    pub fn remove_effect(&self, target: i64, instance: EffectId) -> Event {
        Event::Combat(CombatEvent::EffectRemoved {
            target,
            instance,
            reason: EffectRemoval::Purged,
        })
    }

    pub fn dash(&self, tiles: i32) -> Event {
        Event::Movement(MovementEvent::DashRequested {
            id: self.actor,
            tiles,
        })
    }

    pub fn blink(&self, tiles: i32, effect: Option<(&str, i32)>) -> Event {
        Event::Movement(MovementEvent::BlinkRequested {
            id: self.actor,
            tiles,
            effect: effect.map(|(effect_id, tier)| (effect_id.to_string(), tier)),
        })
    }

    /// Kite-style advance: step in the target or last-movement direction.
    pub fn advance(&self, target: Option<i64>, tiles: i32) -> Event {
        Event::Movement(MovementEvent::AdvanceRequested {
            id: self.actor,
            action_id: self.action_id,
            key: self.ability_key.to_string(),
            target,
            tiles,
        })
    }

    /// Blood Rush-style charge toward an approach tile within `range` metres.
    pub fn charge(&self, target: i64, range: f64) -> Event {
        Event::Movement(MovementEvent::ChargeRequested {
            id: self.actor,
            action_id: self.action_id,
            key: self.ability_key.to_string(),
            target,
            range,
        })
    }

    pub fn schedule(&self, at: u64, phase: Phase, event: Event) -> Event {
        Event::Scheduled {
            at,
            phase,
            event: Box::new(event),
        }
    }

    pub fn ability_hit(&self, spec: &DamageSpec) -> DamageOrigin {
        DamageOrigin::Ability {
            action_id: self.action_id,
            key: self.ability_key.to_string(),
            hit: spec.hit,
        }
    }
}

#[derive(Clone, Copy)]
pub struct EffectCtx<'a> {
    pub world: &'a CombatWorld,
    pub catalog: &'a CombatCatalog,
    pub source: i64,
    pub target: i64,
    pub instance: EffectId,
    /// Damage that just passed mitigation when a hit-taken trigger runs.
    pub loss: i32,
    /// Damage before mitigation when a hit trigger runs.
    pub raw: i32,
    pub hit: i32,
    pub total_hits: i32,
    pub final_request: bool,
    pub slot: u8,
    pub action_id: ActionId,
    pub ability_key: &'a str,
}

impl<'a> EffectCtx<'a> {
    pub fn new(
        world: &'a CombatWorld,
        catalog: &'a CombatCatalog,
        source: i64,
        target: i64,
        instance: EffectId,
    ) -> Self {
        Self {
            world,
            catalog,
            source,
            target,
            instance,
            loss: 0,
            raw: 0,
            hit: 0,
            total_hits: 0,
            final_request: false,
            slot: 0,
            action_id: 0,
            ability_key: "",
        }
    }

    pub fn with_action(mut self, action_id: ActionId, ability_key: &'a str) -> Self {
        self.action_id = action_id;
        self.ability_key = ability_key;
        self
    }

    pub fn with_hit(
        mut self,
        raw: i32,
        hit: i32,
        total_hits: i32,
        final_request: bool,
        slot: u8,
    ) -> Self {
        self.raw = raw;
        self.hit = hit;
        self.total_hits = total_hits;
        self.final_request = final_request;
        self.slot = slot;
        self
    }

    pub fn with_loss(mut self, loss: i32) -> Self {
        self.loss = loss;
        self
    }

    pub fn actor(&self, id: i64) -> Option<&'a Combatant> {
        self.world.actor(id)
    }

    pub fn source(&self) -> Option<&'a Combatant> {
        self.world.actor(self.source)
    }

    pub fn target(&self) -> Option<&'a Combatant> {
        self.world.actor(self.target)
    }

    pub fn definition(&self, effect_id: &str) -> Option<&'a EffectDef> {
        self.catalog.effect(effect_id)
    }

    pub fn target_fraction(&self) -> f64 {
        self.target().map_or(0.0, |target| {
            if target.max_hp() > 0 {
                target.hp as f64 / target.max_hp() as f64
            } else {
                0.0
            }
        })
    }

    pub fn damage(&self, spec: DamageSpec) -> Event {
        self.damage_to(self.target, spec)
    }

    pub fn damage_to(&self, target: i64, mut spec: DamageSpec) -> Event {
        if !spec.is_passive() && matches!(spec.origin, DamageOrigin::Passive) {
            spec.origin = DamageOrigin::Effect {
                instance: self.instance,
            };
        }
        Event::Combat(CombatEvent::DamageRequested {
            source: self.source,
            target,
            spec,
        })
    }

    pub fn heal(&self, amount: i32) -> Event {
        self.heal_to(self.target, amount)
    }

    pub fn heal_to(&self, target: i64, amount: i32) -> Event {
        Event::Combat(CombatEvent::HealRequested {
            source: self.source,
            target,
            amount,
            origin: DamageOrigin::Effect {
                instance: self.instance,
            },
        })
    }

    pub fn apply_effect(&self, effect_id: &str, tier: i32) -> Event {
        self.apply_effect_to(self.target, effect_id, tier, 1)
    }

    pub fn apply_effect_to(&self, target: i64, effect_id: &str, tier: i32, stacks: i32) -> Event {
        effect_apply_event(self.catalog, self.source, target, effect_id, tier, stacks)
    }

    pub fn accessory(&self, effect: &EffectInstance) -> Event {
        Event::Combat(crate::events::CombatEvent::AccessoryUsed {
            actor: effect.target,
            item: crate::game::models::combat::base_key(&effect.effect_id),
            tier: effect.tier,
        })
    }

    pub fn apply_effect_with_duration_to(
        &self,
        target: i64,
        effect_id: &str,
        tier: i32,
        stacks: i32,
        duration_ticks: u64,
    ) -> Event {
        let apply = match self.catalog.effect(effect_id) {
            Some(definition) => {
                EffectApply::from_definition(definition, self.source, target, tier, stacks)
                    .with_duration_ticks(duration_ticks)
            }
            None => EffectApply::unresolved(effect_id, self.source, target, tier, stacks),
        };
        Event::Combat(CombatEvent::EffectApplyRequested { apply })
    }

    pub fn remove_effect(&self, target: i64, instance: EffectId) -> Event {
        Event::Combat(CombatEvent::EffectRemoved {
            target,
            instance,
            reason: EffectRemoval::Purged,
        })
    }

    pub fn schedule(&self, at: u64, phase: Phase, event: Event) -> Event {
        Event::Scheduled {
            at,
            phase,
            event: Box::new(event),
        }
    }
}

#[derive(Clone, Copy)]
pub struct DamageCtx<'a> {
    pub world: &'a CombatWorld,
    pub catalog: &'a CombatCatalog,
    pub source: i64,
    pub target: i64,
    /// Mitigated loss when a hit-taken hook runs.
    pub loss: i32,
    /// True while the damaged actor is running its incoming modifiers.
    pub incoming: bool,
}

impl<'a> DamageCtx<'a> {
    pub fn source_actor(&self) -> Option<&'a Combatant> {
        self.world.actor(self.source)
    }

    pub fn target_actor(&self) -> Option<&'a Combatant> {
        self.world.actor(self.target)
    }

    pub fn definition(&self, ability_key: &str) -> Option<&'a AbilityDef> {
        self.catalog.ability(ability_key)
    }

    pub fn effect(&self, effect_id: &str) -> Option<&'a EffectDef> {
        self.catalog.effect(effect_id)
    }

    pub fn target_fraction(&self) -> f64 {
        self.target_actor().map_or(0.0, |target| {
            if target.max_hp() > 0 {
                target.hp as f64 / target.max_hp() as f64
            } else {
                0.0
            }
        })
    }

    pub fn apply_effect(&self, target: i64, effect_id: &str, tier: i32, stacks: i32) -> Event {
        effect_apply_event(self.catalog, self.source, target, effect_id, tier, stacks)
    }

    /// Apply an effect to the damaged target with that target as its own
    /// source. Reflection and reaction effects use this path.
    pub fn apply_effect_self(&self, effect_id: &str, tier: i32, stacks: i32) -> Event {
        effect_apply_event(
            self.catalog,
            self.target,
            self.target,
            effect_id,
            tier,
            stacks,
        )
    }

    pub fn heal(&self, target: i64, amount: i32) -> Event {
        Event::Combat(CombatEvent::HealRequested {
            source: self.source,
            target,
            amount,
            origin: DamageOrigin::Passive,
        })
    }

    pub fn apply_effect_with_duration_to(
        &self,
        target: i64,
        effect_id: &str,
        tier: i32,
        stacks: i32,
        duration_ticks: u64,
    ) -> Event {
        let apply = match self.catalog.effect(effect_id) {
            Some(definition) => {
                EffectApply::from_definition(definition, self.source, target, tier, stacks)
                    .with_duration_ticks(duration_ticks)
            }
            None => EffectApply::unresolved(effect_id, self.source, target, tier, stacks),
        };
        Event::Combat(CombatEvent::EffectApplyRequested { apply })
    }

    pub fn remove_effect(&self, target: i64, instance: EffectId) -> Event {
        Event::Combat(CombatEvent::EffectRemoved {
            target,
            instance,
            reason: EffectRemoval::Purged,
        })
    }

    pub fn schedule(&self, at: u64, phase: Phase, event: Event) -> Event {
        Event::Scheduled {
            at,
            phase,
            event: Box::new(event),
        }
    }
}

fn effect_apply_event(
    catalog: &CombatCatalog,
    source: i64,
    target: i64,
    effect_id: &str,
    tier: i32,
    stacks: i32,
) -> Event {
    let apply = match catalog.effect(effect_id) {
        Some(definition) => EffectApply::from_definition(definition, source, target, tier, stacks),
        None => EffectApply::unresolved(effect_id, source, target, tier, stacks),
    };
    Event::Combat(CombatEvent::EffectApplyRequested { apply })
}
