//! Shared attack flow for weapon abilities and automatic attacks.
//!
//! Family files implement `AttackBehavior` for the parts that differ. This
//! module owns the power formula, first-hit bonuses, and multi-hit requests.

use crate::events::CombatEvent;
use crate::events::event::Event;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::core::stats::Stat;
use crate::game::combat::state::action::{DamageSpec, DamageType, HitReport, Mitigation};

pub trait AttackBehavior: Sync {
    /// Adjust the power before the shared rounding and damage requests.
    fn modify_power(&self, _ctx: &AbilityCtx<'_>, _tier: i32, _power: &mut f64) -> Vec<Event> {
        Vec::new()
    }

    fn hits(&self, _ctx: &AbilityCtx<'_>, _tier: i32) -> i32 {
        1
    }

    /// Java `DamageRequest.triggersAttackPassives` for this hit. Trident
    /// disables the amulet bonus after the first hit.
    fn triggers_attack_passives(&self, _ctx: &AbilityCtx<'_>, _tier: i32, _index: i32) -> bool {
        true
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

    /// Effects Java queues after damage, independent of whether the target
    /// survives. `after_hit` and `on_kill` cover only one of those cases.
    fn after_requests(&self, _ctx: &AbilityCtx<'_>, _tier: i32) -> Vec<Event> {
        Vec::new()
    }

    fn on_kill(&self, _ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }
}

/// Attach each later hit to the hit before it. The damage handler emits the
/// next request after its own follow-ups, so the amulet bonus lands between
/// hits the way the Java queue orders `ApplyDamage` and its bonus.
fn chain_hits(mut specs: Vec<DamageSpec>) -> Option<DamageSpec> {
    let mut next: Option<DamageSpec> = None;
    for spec in specs.iter_mut().rev() {
        spec.pending_hits = next.take().into_iter().collect();
        next = Some(spec.clone());
    }
    next
}

pub fn resolve<B: AttackBehavior>(ctx: &AbilityCtx<'_>, tier: i32, behavior: &B) -> Vec<Event> {
    let Some(definition) = ctx.definition() else {
        return Vec::new();
    };
    let Some(actor) = ctx.actor() else {
        return Vec::new();
    };
    if actor.is_monster() {
        if let Some(shares) = ctx.incoming {
            return resolve_monster_target(ctx, tier, definition, behavior, shares);
        }
        return resolve_monster(ctx);
    }
    let Some(target) = ctx.target() else {
        return Vec::new();
    };
    let power = f64::from(definition.base_power)
        + f64::from(actor.attack_power()) * definition.attack_power_multiplier
        + f64::from(actor.skill_power()) * definition.skill_power_multiplier;
    let mut events = Vec::new();
    let mut power = power;
    events.extend(behavior.modify_power(ctx, tier, &mut power));
    if power == 0.0 {
        return events;
    }
    if target.is_monster() {
        events.push(Event::Combat(CombatEvent::MonsterRetaliate {
            actor: target.id,
            source: actor.id,
        }));
    }
    let raw = power.round().max(1.0) as i32;
    let hits = behavior.hits(ctx, tier).max(1);
    let skip_after_hit = behavior.skip_after_hit(ctx, tier);

    let mut specs = Vec::new();
    for index in 0..hits {
        let mut spec = DamageSpec::fixed(raw);
        spec.damage_type = damage_type(&definition.damage_type);
        spec.mitigation = behavior.mitigation(tier);
        spec.hit = index + 1;
        spec.total_hits = hits;
        spec.final_request = index + 1 == hits;
        spec.triggers_attack_passives = behavior.triggers_attack_passives(ctx, tier, index);
        spec.skip_after_hit = skip_after_hit && index + 1 == hits;
        spec.skip_timed_block =
            ctx.slot != 0 && crate::game::combat::abilities::is_attack_only(&ctx.ability_key);
        spec.lifesteal = true;
        spec.tags.push("ability".to_string());
        if ctx.slot == 0 {
            spec.tags.push("attack".to_string());
            spec.tags.push("basic".to_string());
        } else {
            spec.tags.push("skill".to_string());
        }
        specs.push(spec);
    }
    if let Some(spec) = chain_hits(specs) {
        events.push(ctx.damage_to(target.id, spec));
    }
    events.extend(behavior.after_requests(ctx, tier));
    events
}

fn resolve_monster(ctx: &AbilityCtx<'_>) -> Vec<Event> {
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
        && ctx.in_range(monster.reach)
        && ctx.actor().and_then(|actor| actor.target) == Some(target.id)
    {
        vec![target.id]
    } else {
        Vec::new()
    };
    let shares = if nova && monster.collector {
        i32::try_from(targets.len()).unwrap_or(i32::MAX).max(1)
    } else {
        1
    };
    targets
        .into_iter()
        .map(|target| {
            Event::Combat(CombatEvent::MonsterIncomingTarget {
                actor: ctx.actor,
                action_id: ctx.action_id,
                ability_key: ctx.ability_key.to_string(),
                tier: ctx.tier,
                slot: ctx.slot,
                target,
                shares,
            })
        })
        .collect()
}

fn resolve_monster_target<B: AttackBehavior>(
    ctx: &AbilityCtx<'_>,
    tier: i32,
    definition: &crate::content::combat::AbilityDef,
    behavior: &B,
    shares: i32,
) -> Vec<Event> {
    let Some(actor) = ctx.actor() else {
        return Vec::new();
    };
    let Some(monster) = ctx.monster() else {
        return Vec::new();
    };
    let Some(target) = ctx.target() else {
        return Vec::new();
    };
    if target.hp <= 0 {
        return Vec::new();
    }
    let nova = ctx.monster_nova();
    let area = !monster.area_event.is_empty();
    let pending = !monster.basic.is_empty() || ctx.slot != 0;
    let mut events = Vec::new();
    let raw;
    let hits;
    let mitigation;
    let skip_after_hit;
    if nova {
        raw = (monster.nova_power / shares.max(1)).max(1);
        hits = 1;
        mitigation = Mitigation::Normal;
        skip_after_hit = false;
    } else if pending {
        let attack = actor.stats.get_base(Stat::AttackPower) + 3 * actor.count("confident_shot");
        let skill_power = actor.stats.get_base(Stat::SkillPower)
            * (100 - 5 * actor.count("disrupt")).max(0)
            / 100;
        let mut power = f64::from(definition.base_power)
            + f64::from(attack) * definition.attack_power_multiplier
            + f64::from(skill_power) * definition.skill_power_multiplier;
        skip_after_hit = behavior.skip_after_hit(ctx, tier);
        events.extend(behavior.modify_power(ctx, tier, &mut power));
        if power == 0.0 {
            return events;
        }
        raw = power.round().max(1.0) as i32;
        hits = behavior.hits(ctx, tier).max(1);
        mitigation = behavior.mitigation(tier);
    } else {
        // A natural attack has no weapon type, so it uses whichever of the
        // two power stats the gear raises more.
        let base = if monster.innate_power > 0 {
            monster.innate_power
        } else {
            definition.base_power
        };
        raw = base
            + actor
                .stats
                .get_base(Stat::SkillPower)
                .max(actor.stats.get_base(Stat::AttackPower));
        hits = 1;
        mitigation = Mitigation::Normal;
        skip_after_hit = false;
    }

    let mut specs = Vec::new();
    for index in 0..hits {
        let mut spec = DamageSpec::fixed(raw);
        spec.damage_type = damage_type(&definition.damage_type);
        spec.mitigation = mitigation;
        spec.hit = index + 1;
        spec.total_hits = hits;
        spec.final_request = index + 1 == hits;
        spec.triggers_attack_passives = behavior.triggers_attack_passives(ctx, tier, index);
        spec.skip_after_hit = skip_after_hit && index + 1 == hits;
        spec.skip_timed_block =
            ctx.slot != 0 && crate::game::combat::abilities::is_attack_only(&ctx.ability_key);
        spec.lifesteal = false;
        spec.tags.push("ability".to_string());
        if ctx.slot == 0 {
            spec.tags.push("attack".to_string());
            spec.tags.push("basic".to_string());
        } else {
            spec.tags.push("skill".to_string());
        }
        if nova {
            spec.tags.push("nova".to_string());
        } else if area {
            spec.tags.push("area".to_string());
        }
        specs.push(spec);
    }
    if let Some(spec) = chain_hits(specs) {
        events.push(ctx.damage_to(target.id, spec));
    }
    events.extend(behavior.after_requests(ctx, tier));
    events
}

pub fn after_hit<B: AttackBehavior>(
    ctx: &AbilityCtx<'_>,
    tier: i32,
    hit: &HitReport,
    behavior: &B,
) -> Vec<Event> {
    if hit.skip_after_hit {
        return Vec::new();
    }
    if ctx.actor().is_some_and(|actor| actor.is_monster())
        && (ctx.monster_nova()
            || (ctx.slot == 0
                && ctx
                    .monster()
                    .is_some_and(|monster| monster.basic.is_empty())))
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

/// Plain distance between the source and target. Java's polearm and charge
/// skills scale from `Position.distanceTo` and do not remove a body radius.
pub fn gap(ctx: &AbilityCtx<'_>) -> f64 {
    let Some(actor) = ctx.actor() else {
        return 0.0;
    };
    let Some(target) = ctx.target() else {
        return 0.0;
    };
    let (Some(actor_point), Some(target_point)) =
        (ctx.position_of(actor.id), ctx.position_of(target.id))
    else {
        return 0.0;
    };
    crate::game::combat::core::geometry::tile_distance(actor_point, target_point)
}

/// Polearm and charge scaling. Java rounds the action power, multiplies, then
/// truncates the product and never goes below 1.
pub fn gap_scale(power: f64, gap: f64) -> f64 {
    (power.round() * (0.5 + 0.75 * gap.clamp(0.0, 2.0)))
        .trunc()
        .max(1.0)
}

fn damage_type(value: &str) -> DamageType {
    match value {
        "magic" | "fire" | "shadow" => DamageType::Magical,
        _ => DamageType::Physical,
    }
}

#[cfg(test)]
mod tests {
    use super::gap_scale;

    #[test]
    fn gap_scale_truncates_after_multiplying() {
        assert_eq!(gap_scale(30.0, 0.0), 15.0);
        assert_eq!(gap_scale(30.0, 1.0), 37.0);
        assert_eq!(gap_scale(30.0, 2.0), 60.0);
    }
}
