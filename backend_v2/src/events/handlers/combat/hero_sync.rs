use anyhow::Result;

use crate::events::event::{Event, Phase};
use crate::events::{CombatEvent, MovementEvent};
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
        actor.duel_ready = old.duel_ready;
        actor.duel_leave = old.duel_leave;
        actor.duel_hp = old.duel_hp;
        actor.revive_at = old.revive_at;
        actor.next_regen = old.next_regen;
        actor.next_stride = old.next_stride;
        actor.heading = old.heading;
        actor.has_heading = old.has_heading;
        actor.heading_tick = old.heading_tick;
        actor.pending_skill = old.pending_skill;
        actor.lost_since = old.lost_since;
        actor.resume = old.resume;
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
    actor.safe = sim.world.player_safe(id);
    sim.combat.insert_actor(actor);

    let mut events = crate::game::services::combat::sync_carriers(sim, id);
    if let Some(actor) = sim.combat.actor_mut(id) {
        if actor.dead || actor.hp <= 0 {
            actor.hp = 0;
            actor.dead = true;
        } else {
            actor.hp = actor.hp.clamp(1, actor.max_hp());
        }
    }
    let speed = sim
        .combat
        .actor(id)
        .map(|actor| actor.move_speed())
        .unwrap_or(100);
    events.push(Event::Movement(MovementEvent::SpeedChanged {
        id,
        percent: speed,
    }));
    if !had_actor {
        events.push(crate::events::scheduled_turn(
            sim,
            id,
            sim.tick + 5,
            Phase::Simulation,
            Event::Combat(CombatEvent::HeroUpdateDue { actor: id }),
        ));
    }
    Ok(events)
}
