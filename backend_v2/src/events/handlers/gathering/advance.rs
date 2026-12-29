use crate::events::Event;
use crate::events::handlers::{combat, inventory};
use crate::game::combat::core::actions;
use crate::game::models::movement::MovementOwner;
use crate::sim::state::Sim;

use super::common;

/// One hero turn of gathering, called after effects and heading and before
/// the rooted and controlled checks, matching `Battle.turn`.
pub(super) fn handle(sim: &mut Sim, actor: i64) -> Vec<Event> {
    let Some(work) = sim
        .combat
        .actor(actor)
        .and_then(|actor_ref| actor_ref.gathering)
    else {
        return Vec::new();
    };
    let Some(region) = sim
        .combat
        .actor(actor)
        .and_then(|actor_ref| actor_ref.region.clone())
    else {
        return combat::cancel_actor(sim, actor);
    };
    let Some(snapshot) = sim.world.snapshot(actor) else {
        return combat::cancel_actor(sim, actor);
    };
    let (hp, controlled, rooted, active, casting, forced) = {
        let Some(actor_ref) = sim.combat.actor(actor) else {
            return Vec::new();
        };
        (
            actor_ref.hp,
            actor_ref.controlled(&sim.catalogs.combat),
            actor_ref.rooted(&sim.catalogs.combat),
            actor_ref.duel_start.is_some(),
            actions::cast_action(actor_ref).is_some(),
            snapshot.owner == MovementOwner::Forced,
        )
    };
    let tool = common::main_hand(sim, actor);
    let Some(node) = sim.gathering.node(&region, work).cloned() else {
        return combat::cancel_actor(sim, actor);
    };
    let tool_matches = tool
        .as_ref()
        .is_some_and(|tool| common::matches(tool, &node));
    let tool_uid_ok = node.tool == 0 || tool.as_ref().is_some_and(|tool| tool.uid == node.tool);
    if hp <= 0
        || controlled
        || rooted
        || active
        || casting
        || forced
        || node.hp == 0
        || node.id != work
        || !tool_matches
        || (node.worker != 0 && node.worker != actor)
        || !tool_uid_ok
    {
        return combat::cancel_actor(sim, actor);
    }
    if !common::close(sim, actor, &region, &node) {
        if node.worker != 0 || !snapshot.moving {
            return combat::cancel_actor(sim, actor);
        }
        return Vec::new();
    }
    let now = sim.tick as i64;
    if node.worker == 0 {
        sim.world.stop(actor, now);
        if let Some(node_ref) = sim.gathering.node_mut(&region, work) {
            node_ref.worker = actor;
            node_ref.tool = tool.as_ref().map(|tool| tool.uid).unwrap_or(0);
        }
    }
    let gear = tool
        .as_ref()
        .and_then(|tool| sim.catalogs.items.gear_tier(&tool.key, tool.tier));
    let speed = gear
        .as_ref()
        .and_then(|tier| tier.stat("gather_speed_ms"))
        .unwrap_or(0)
        .clamp(400, 5000);
    let power = gear
        .as_ref()
        .and_then(|tier| tier.stat("gather_power"))
        .unwrap_or(0)
        .clamp(1, 96) as i32;
    let (contact, hp_before) = {
        let Some(node_ref) = sim.gathering.node_mut(&region, work) else {
            return combat::cancel_actor(sim, actor);
        };
        if now >= node_ref.next && node_ref.contact == 0 {
            let interval = speed / 10;
            node_ref.start = now;
            node_ref.contact = now + interval * 3 / 5;
            node_ref.next = now + interval;
        }
        let contact = node_ref.contact;
        let hp_before = node_ref.hp;
        if contact != 0 && now >= contact {
            node_ref.contact = 0;
        }
        (contact, hp_before)
    };
    if contact == 0 || now < contact {
        return Vec::new();
    }
    if hp_before == 1 {
        let amount = sim.gathering.roll_amount(&region, power);
        let key = if node.kind == "ore" {
            "ore"
        } else {
            "wood_log"
        }
        .to_string();
        let label = if node.kind == "ore" {
            "Iron ore"
        } else {
            "Wood logs"
        };
        let Some(point) = node.point() else {
            return combat::cancel_actor(sim, actor);
        };
        let mut events = match inventory::gather::apply(sim, actor, key, amount, point) {
            Ok(events) => events,
            Err(_) => {
                if let Some(actor_ref) = sim.combat.actor_mut(actor) {
                    actor_ref.message = "Could not save the drop. Try again.".to_string();
                }
                return combat::cancel_actor(sim, actor);
            }
        };
        sim.resource_flow.farmed(&node.kind, &region, amount);
        if let Some(hero) = sim.heroes.get_mut(&actor) {
            hero.loot = true;
        }
        if let Some(actor_ref) = sim.combat.actor_mut(actor) {
            actor_ref.message = format!("{label} \u{00d7}{amount} dropped");
        }
        if let Some(node_ref) = sim.gathering.node_mut(&region, work) {
            node_ref.due = now + node_ref.cooldown;
        }
        events.extend(combat::cancel_actor(sim, actor));
        if let Some(node_ref) = sim.gathering.node_mut(&region, work) {
            node_ref.hp -= 1;
        }
        return events;
    }
    if let Some(node_ref) = sim.gathering.node_mut(&region, work) {
        node_ref.hp -= 1;
    }
    Vec::new()
}
