use anyhow::Result;
use std::collections::BTreeMap;

use crate::events::event::{Event, Phase};
use crate::events::{CombatEvent, MovementEvent};
use crate::game::combat::core::effects;
use crate::game::combat::state::effect::{EffectApply, EffectRemoval};
use crate::game::combat::state::hero as bridge;
use crate::sim::state::Sim;

/// Create or refresh a hero combatant from the legacy row and inventory.
///
/// Live state is kept from an existing actor so an equipment refresh does not
/// reset health, effects, cooldowns, or a running action.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(hero) = sim.heroes.get(&id) else {
        if let Some(mut actor) = sim.combat.remove_actor(id) {
            actor.action = None;
        }
        return Ok(Vec::new());
    };
    let Some(inventory) = sim.inventories.get(&id) else {
        return Ok(Vec::new());
    };
    let _ = inventory;
    let snapshot = sim.world.snapshot(id);
    let point = snapshot.as_ref().map(|value| value.position);
    let region = snapshot.as_ref().map(|value| value.region.clone());
    let fresh = bridge::from_hero(hero, &sim.catalogs.items, point, region, sim.tick);
    let had_actor = sim.combat.actor(id).is_some();
    let mut actor = fresh;
    if let Some(old) = sim.combat.actor(id) {
        actor.hp = old.hp;
        actor.dead = old.dead;
        actor.action = old.action.clone();
        actor.suspended_action = old.suspended_action.clone();
        actor.target = old.target;
        actor.target_generation = old.target_generation;
        actor.effects = old.effects.clone();
        actor.item_uids = old.item_uids.clone();
        actor.item_cooldowns = old.item_cooldowns.clone();
        actor.cooldowns = old.cooldowns.clone();
        actor.gcd_until = old.gcd_until;
        actor.next_attack = old.next_attack;
        actor.engaged_until = old.engaged_until;
        actor.aggressive = old.aggressive;
        actor.manual = old.manual;
        actor.foes = old.foes.clone();
        actor.inspected = old.inspected;
        actor.opponent = old.opponent;
        actor.invited = old.invited;
        actor.expires = old.expires;
        actor.duel_start = old.duel_start;
        actor.revive_at = old.revive_at;
        actor.next_regen = old.next_regen;
        actor.next_stride = old.next_stride;
        actor.heading = old.heading;
        actor.has_heading = old.has_heading;
        actor.heading_tick = old.heading_tick;
        actor.pending_skill = old.pending_skill;
        actor.gathering = old.gathering;
        actor.message = old.message.clone();
        if actor.point.is_none() {
            actor.point = old.point;
        }
        if actor.region.is_none() {
            actor.region = old.region.clone();
        }
    }
    let target_ok = actor
        .target
        .is_some_and(|target| sim.combat.hostile(id, target));
    if !target_ok {
        actor.target = None;
    }
    let inspected_ok = actor
        .inspected
        .is_some_and(|target| sim.combat.actor(target).is_some());
    if !inspected_ok {
        actor.inspected = None;
    }
    sim.combat.insert_actor(actor);

    let mut events = sync_carriers(sim, id);
    if let Some(actor) = sim.combat.actor_mut(id) {
        if actor.dead || actor.hp <= 0 {
            actor.hp = 0;
            actor.dead = true;
        } else {
            actor.hp = actor.hp.clamp(1, actor.max_hp());
        }
    }
    let speed = sim.combat.actor(id).map(|actor| actor.move_speed()).unwrap_or(100);
    events.push(Event::Movement(MovementEvent::SpeedChanged {
        id,
        percent: speed,
    }));
    if !had_actor {
        events.push(Event::Scheduled {
            at: sim.tick + 5,
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::HeroUpdateDue { actor: id })),
        });
    }
    Ok(events)
}

/// Add and remove carrier effects to match the hero's worn gear. The gear
/// catalog maps each item tier to its passive effect ids.
pub(super) fn sync_carriers(sim: &mut Sim, id: i64) -> Vec<Event> {
    let catalog = sim.catalogs.combat.clone();
    let desired = sim
        .heroes
        .get(&id)
        .map(|hero| bridge::passives(hero, &sim.catalogs.items))
        .unwrap_or_default();
    let mut events = Vec::new();
    let existing: Vec<(u64, String, i32)> = sim
        .combat
        .actor(id)
        .map(|actor| {
            actor
                .effects
                .entries()
                .iter()
                .filter(|effect| {
                    catalog
                        .effect(&effect.effect_id)
                        .is_some_and(|definition| definition.carrier)
                })
                .map(|effect| (effect.id, effect.effect_id.clone(), effect.tier))
                .collect()
        })
        .unwrap_or_default();
    for (instance, key, tier) in existing {
        let keep = desired.get(&key).is_some_and(|wanted| *wanted == tier);
        if !keep {
            events.extend(effects::remove(
                &mut sim.combat,
                &catalog,
                id,
                instance,
                EffectRemoval::Unequipped,
            ));
        }
    }
    let present: BTreeMap<String, i32> = sim
        .combat
        .actor(id)
        .map(|actor| {
            actor
                .effects
                .entries()
                .iter()
                .filter(|effect| {
                    catalog
                        .effect(&effect.effect_id)
                        .is_some_and(|definition| definition.carrier)
                })
                .map(|effect| (effect.effect_id.clone(), effect.tier))
                .collect()
        })
        .unwrap_or_default();
    for (key, tier) in desired {
        if present.get(&key).is_some_and(|current| *current == tier) {
            continue;
        }
        let Some(definition) = catalog.effect(&key) else {
            eprintln!("[combat] hero {id} has missing passive {key}");
            continue;
        };
        let apply = EffectApply::from_definition(definition, id, id, tier, 1, 0, 0);
        if let Some(applied) = effects::apply(&mut sim.combat, &catalog, sim.tick, apply) {
            events.extend(applied.events);
        }
    }
    events
}
