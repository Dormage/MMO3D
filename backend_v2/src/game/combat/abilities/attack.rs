//! Shared attack flow for weapon abilities and automatic attacks.
//!
//! Family files implement `AttackBehavior` for the parts that differ. This
//! module owns the power formula, first-hit bonuses, multi-hit requests, and
//! the generic interruption rule.

use crate::events::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::{DamageSpec, DamageType, HitReport, Mitigation};

pub trait AttackBehavior: Sync {
    /// Adjust the power before the shared rounding and damage requests.
    fn modify_power(&self, _ctx: &AbilityCtx<'_>, _tier: i32, _power: &mut f64) -> Vec<Event> {
        Vec::new()
    }

    fn hits(&self, _ctx: &AbilityCtx<'_>, _tier: i32) -> i32 {
        1
    }

    fn mitigation(&self, _tier: i32) -> Mitigation {
        Mitigation::Normal
    }

    /// Return true when the ability must not run its after-hit hook, such as
    /// `shatter` against a shielded target.
    fn skip_after_hit(&self, _ctx: &AbilityCtx<'_>, _tier: i32) -> bool {
        false
    }

    fn after_hit(&self, _ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }

    fn on_kill(&self, _ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }
}

pub fn resolve<B: AttackBehavior>(ctx: &AbilityCtx<'_>, tier: i32, behavior: &B) -> Vec<Event> {
    let Some(definition) = ctx.definition() else {
        return Vec::new();
    };
    let Some(actor) = ctx.actor() else {
        return Vec::new();
    };
    if actor.is_monster() {
        return resolve_monster(ctx, tier, definition, behavior);
    }
    let Some(target) = ctx.target() else {
        return Vec::new();
    };
    let power = f64::from(definition.base_power)
        + f64::from(actor.attack_power()) * definition.attack_power_multiplier
        + f64::from(actor.magic()) * definition.skill_power_multiplier;
    let mut power = power;
    let mut events = behavior.modify_power(ctx, tier, &mut power);
    if power <= 0.0 {
        return events;
    }
    let raw = power.round().max(1.0) as i32;
    let hits = behavior.hits(ctx, tier).max(1);

    let mut bonus = 0;
    if let Some(counter) = actor.effects.find_by_key("counter_strike") {
        bonus = 180 + 20 * counter.tier;
        events.push(ctx.remove_effect(ctx.actor, counter.id));
    }
    if ctx.slot != 0
        && let Some(blink) = actor.effects.find_by_key("blink_focus")
    {
        bonus += 20;
        events.push(ctx.remove_effect(ctx.actor, blink.id));
    }
    if target.is_hero()
        && target.controlled(ctx.catalog)
        && let Some(action) = &target.action
        && !action.resolved
    {
        events.push(Event::Combat(CombatEvent::ActionInterrupted {
            actor: target.id,
            action_id: action.id,
            reason: "interrupted".to_string(),
        }));
    }

    for index in 0..hits {
        let mut spec = DamageSpec::fixed(raw);
        spec.damage_type = damage_type(&definition.damage_type);
        spec.mitigation = behavior.mitigation(tier);
        spec.hit = index + 1;
        spec.total_hits = hits;
        spec.final_request = index + 1 == hits;
        spec.bonus_percent = if index == 0 { bonus } else { 0 };
        spec.lifesteal = true;
        spec.tags.push("ability".to_string());
        if ctx.slot == 0 {
            spec.tags.push("basic".to_string());
        }
        events.push(ctx.damage_to(target.id, spec));
    }
    events
}

fn resolve_monster<B: AttackBehavior>(
    ctx: &AbilityCtx<'_>,
    tier: i32,
    definition: &crate::content::combat::AbilityDef,
    behavior: &B,
) -> Vec<Event> {
    let Some(monster) = ctx.monster() else {
        return Vec::new();
    };
    let nova = ctx.monster_nova();
    let area = !monster.area_event.is_empty();
    let targets = if nova {
        ctx.monster_targets(f64::from(monster.nova_radius))
    } else if area {
        ctx.monster_targets(monster.reach)
    } else if let Some(target) = ctx.target()
        && target.hp > 0
        && !target.has_tag(ctx.catalog, "stealth")
        && ctx.in_range(monster.reach)
        && ctx.actor().and_then(|actor| actor.target) == Some(target.id)
    {
        vec![target.id]
    } else {
        Vec::new()
    };
    if targets.is_empty() {
        return Vec::new();
    }

    let mut events = Vec::new();
    let raw;
    let hits;
    if nova {
        let shares = if monster.collector {
            i32::try_from(targets.len()).unwrap_or(i32::MAX)
        } else {
            1
        };
        raw = (monster.nova_power / shares.max(1)).max(1);
        hits = 1;
    } else {
        let power = f64::from(definition.base_power)
            + f64::from(ctx.actor().map_or(0, |actor| actor.attack_power()))
                * definition.attack_power_multiplier
            + f64::from(ctx.actor().map_or(0, |actor| actor.magic()))
                * definition.skill_power_multiplier;
        let mut power = power;
        if !area {
            events.extend(behavior.modify_power(ctx, tier, &mut power));
        }
        if power <= 0.0 {
            return events;
        }
        raw = power.round().max(1.0) as i32;
        hits = if area {
            1
        } else {
            behavior.hits(ctx, tier).max(1)
        };
    }

    for id in targets {
        for index in 0..hits {
            let mut spec = DamageSpec::fixed(raw);
            spec.damage_type = damage_type(&definition.damage_type);
            spec.mitigation = if nova {
                Mitigation::Normal
            } else {
                behavior.mitigation(tier)
            };
            spec.hit = index + 1;
            spec.total_hits = hits;
            spec.final_request = index + 1 == hits;
            spec.lifesteal = false;
            spec.tags.push("ability".to_string());
            if ctx.slot == 0 {
                spec.tags.push("basic".to_string());
            }
            if nova {
                spec.tags.push("nova".to_string());
            } else if area {
                spec.tags.push("area".to_string());
            }
            events.push(ctx.damage_to(id, spec));
        }
    }
    events
}

pub fn after_hit<B: AttackBehavior>(
    ctx: &AbilityCtx<'_>,
    tier: i32,
    hit: &HitReport,
    behavior: &B,
) -> Vec<Event> {
    if behavior.skip_after_hit(ctx, tier) {
        return Vec::new();
    }
    if ctx.actor().is_some_and(|actor| actor.is_monster())
        && (ctx.monster_nova()
            || ctx
                .monster()
                .is_some_and(|monster| !monster.area_event.is_empty()))
    {
        return Vec::new();
    }
    behavior.after_hit(ctx, tier, hit)
}

pub fn on_kill<B: AttackBehavior>(
    ctx: &AbilityCtx<'_>,
    tier: i32,
    hit: &HitReport,
    behavior: &B,
) -> Vec<Event> {
    behavior.on_kill(ctx, tier, hit)
}

/// Distance between the source and target after removing a body radius. The
/// old runtime removed the source radius for monsters and the target radius
/// for heroes.
pub fn gap(ctx: &AbilityCtx<'_>) -> f64 {
    let Some(actor) = ctx.actor() else {
        return 0.0;
    };
    let Some(target) = ctx.target() else {
        return 0.0;
    };
    let (Some(actor_point), Some(target_point)) = (actor.point, target.point) else {
        return 0.0;
    };
    let distance = crate::game::combat::core::geometry::distance(actor_point, target_point);
    let radius = if actor.is_monster() {
        actor.radius
    } else {
        target.radius
    };
    distance - radius
}

/// Polearm and charge scaling. The returned power is rounded the same way the
/// old runtime rounded it.
pub fn gap_scale(power: f64, gap: f64) -> f64 {
    (power.round() * (0.5 + 0.75 * gap.clamp(0.0, 2.0)))
        .round()
        .max(1.0)
}

fn damage_type(value: &str) -> DamageType {
    match value {
        "magic" | "fire" | "shadow" => DamageType::Magical,
        _ => DamageType::Physical,
    }
}
