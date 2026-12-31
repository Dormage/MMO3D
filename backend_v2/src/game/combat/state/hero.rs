//! Bridge between the legacy hero row and a combatant.
//!
//! Ability and gear keys stay in the legacy model while the backend is being
//! ported. This module copies their effects into the stat sheet and copies
//! the live combat state back for saves and the remaining session checks.

use std::collections::BTreeMap;

use crate::content::items::ItemCatalog;
use crate::game::combat::core::stats::{ModifierSource, Stat, StatPhase, StatSheet};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::world::CombatWorld;
use crate::game::models::combat::{BASE_STATS, Hero, SLOTS, attack_speed};
use crate::game::models::nav::Point;

/// Build a fresh hero combatant from the current inventory and combat save.
pub fn from_hero(
    hero: &Hero,
    items: &ItemCatalog,
    point: Option<Point>,
    region: Option<String>,
    _now: u64,
) -> Combatant {
    let mut actor = Combatant::new_hero(hero.id, hero.name.clone(), point);
    actor.region = region;
    actor.stats = base_sheet(hero, items);
    actor.original_max_hp = actor.max_hp();
    actor.hp = hero.unit.hp.clamp(0, actor.max_hp());
    actor.dead = actor.hp <= 0;
    actor.abilities = abilities(hero, items);
    actor.item_uids = item_uids(hero);
    actor.item_cooldowns = item_cooldowns(hero);
    actor.gcd_until = non_negative(hero.gcd);
    actor.next_attack = non_negative(hero.unit.next_attack);
    actor.engaged_until = non_negative(hero.engaged_until);
    actor.aggressive = hero.aggressive;
    actor.manual = hero.manual;
    actor.foes = hero
        .foes
        .iter()
        .filter_map(|(foe, until)| (*foe != 0 && *until > 0).then_some((*foe, *until as u64)))
        .collect();
    actor.target = wire_target(hero.target);
    actor.inspected = wire_target(hero.inspected);
    actor.opponent = (hero.opponent != 0).then_some(hero.opponent);
    actor.party = hero.party;
    actor.invited = hero.invited;
    actor.expires = non_negative(hero.expires);
    actor.duel_start = hero.duel_start;
    actor.duel_ready = non_negative(hero.duel_ready);
    actor.revive_at = non_negative(hero.revive);
    actor.next_regen = non_negative(hero.rest);
    actor.next_stride = non_negative(hero.next_stride);
    actor.heading = (hero.dx, hero.dz);
    actor.has_heading = hero.has_heading;
    actor.heading_tick = hero.heading_tick;
    actor.pending_skill = (hero.pending_skill != 0).then_some(hero.pending_skill as u8);
    actor
}

/// Resolve the base stat sheet for a hero from the legacy stat map.
pub fn base_sheet(hero: &Hero, _items: &ItemCatalog) -> StatSheet {
    let stat = |key: &str| {
        hero.stats.get(key).copied().unwrap_or_else(|| {
            BASE_STATS
                .iter()
                .find(|(stat, _)| *stat == key)
                .map_or(0, |(_, value)| *value)
        })
    };
    let mut sheet = StatSheet::new();
    sheet.set_base(Stat::AttackPower, stat("attack_power"));
    sheet.set_base(Stat::SkillPower, stat("skill_power"));
    sheet.set_base(Stat::Defense, stat("defense"));
    sheet.set_base(Stat::MaxHp, stat("max_hp"));
    sheet.set_base(Stat::BaseRegen, stat("base_regen"));
    sheet.set_base(
        Stat::CombatSpeed,
        attack_speed(stat("combat_speed"), stat("combat_speed_percent")),
    );
    sheet.set_base(Stat::CooldownReduction, stat("cooldown_reduction_percent"));
    sheet.set_base(Stat::MoveSpeed, 100 + stat("move_speed_percent"));
    sheet.set_base(Stat::Lifesteal, stat("lifesteal"));
    let attack_percent = stat("attack_power_percent");
    if attack_percent != 0 {
        sheet.add(
            Stat::AttackPower,
            StatPhase::BasePercent,
            attack_percent,
            ModifierSource::Equipment,
        );
    }
    let defense_percent = stat("defense_percent");
    if defense_percent != 0 {
        sheet.add(
            Stat::Defense,
            StatPhase::BasePercent,
            defense_percent,
            ModifierSource::Equipment,
        );
    }
    sheet
}

pub fn abilities(hero: &Hero, items: &ItemCatalog) -> BTreeMap<u8, String> {
    let mut result = BTreeMap::new();
    for slot in 0..SLOTS.len() {
        let key = hero.action(slot, items);
        if !key.is_empty() {
            result.insert(slot as u8, key);
        }
    }
    result
}

pub fn item_uids(hero: &Hero) -> BTreeMap<u8, u64> {
    SLOTS
        .iter()
        .enumerate()
        .filter_map(|(slot, name)| {
            hero.worn
                .get(*name)
                .map(|item| (slot as u8, item.uid as u64))
        })
        .collect()
}

pub fn item_cooldowns(hero: &Hero) -> BTreeMap<u64, u64> {
    hero.cooldowns
        .iter()
        .filter_map(|(uid, end)| (*uid > 0 && *end > 0).then_some((*uid as u64, *end as u64)))
        .collect()
}

/// Passive effect ids from the equipped gear, with the gear tier carried into
/// the effect instance.
pub fn passives(hero: &Hero, items: &ItemCatalog) -> BTreeMap<String, i32> {
    let mut result = BTreeMap::new();
    for item in hero.worn.values() {
        let Some(tier) = items.gear_tier(&item.key, item.tier) else {
            continue;
        };
        for key in tier.passives {
            result.entry(key).or_insert(item.tier);
        }
    }
    result
}

/// Copy live combat state back into the legacy row for saves and session
/// gates that still read the old model.
pub fn sync_to_hero(
    hero: &mut Hero,
    actor: &Combatant,
    world: &CombatWorld,
    _items: &ItemCatalog,
    _now: u64,
) {
    hero.unit.hp = actor.hp;
    hero.unit.original = actor.original_max_hp;
    hero.unit.max = actor.max_hp();
    hero.unit.next_attack = actor.next_attack as i64;
    hero.target = to_wire(actor.target, world);
    hero.inspected = to_wire(actor.inspected, world);
    hero.opponent = actor.opponent.unwrap_or(0);
    hero.invited = actor.invited;
    hero.expires = actor.expires as i64;
    hero.manual = actor.manual;
    hero.gcd = actor.gcd_until as i64;
    hero.engaged_until = actor.engaged_until as i64;
    hero.aggressive = actor.aggressive;
    hero.foes = actor
        .foes
        .iter()
        .map(|(foe, until)| (*foe, *until as i64))
        .collect();
    hero.duel_start = actor.duel_start;
    hero.duel_ready = actor.duel_ready as i64;
    hero.revive = actor.revive_at as i64;
    hero.rest = actor.next_regen as i64;
    hero.next_stride = actor.next_stride as i64;
    hero.dx = actor.heading.0 as i32;
    hero.dz = actor.heading.1 as i32;
    hero.has_heading = actor.has_heading;
    hero.heading_tick = actor.heading_tick;
    hero.pending_skill = actor.pending_skill.unwrap_or(0) as usize;
    hero.cast = None;
    hero.cooldowns = actor
        .item_cooldowns
        .iter()
        .map(|(uid, end)| (*uid as i64, *end as i64))
        .collect();
}

fn wire_target(target: i64) -> Option<i64> {
    (target != 0).then_some(target.unsigned_abs() as i64)
}

fn to_wire(target: Option<i64>, world: &CombatWorld) -> i64 {
    let Some(target) = target else {
        return 0;
    };
    if world.actor(target).is_some_and(|actor| actor.is_hero()) {
        -target
    } else {
        target
    }
}

fn non_negative(value: i64) -> u64 {
    value.max(0) as u64
}
