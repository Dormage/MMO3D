use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::game::combat::core::effects;
use crate::game::combat::core::stats::Stat;
use crate::game::combat::state::hero as bridge;
use crate::sim::state::Sim;

/// Rebuild the hero's base stats, abilities, and item cooldowns after the
/// inventory changed, then sync the carrier effects for the new gear.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(hero) = sim.heroes.get(&id) else {
        return Ok(Vec::new());
    };
    let base = bridge::base_sheet(hero, &sim.catalogs.items);
    let original_max = base.resolve(Stat::MaxHp).max(1);
    let abilities = bridge::abilities(hero, &sim.catalogs.items);
    let item_uids = bridge::item_uids(hero);
    let item_cooldowns = bridge::item_cooldowns(hero);
    let Some(actor) = sim.combat.actor_mut(id) else {
        return Ok(Vec::new());
    };
    actor.stats = base;
    actor.original_max_hp = original_max;
    actor.abilities = abilities;
    actor.item_uids = item_uids;
    actor.item_cooldowns = item_cooldowns;

    let mut events = crate::game::services::combat::sync_carriers(sim, id);
    let catalog = sim.catalogs.combat.clone();
    effects::rebuild_stats(&mut sim.combat, &catalog, id);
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
    Ok(events)
}
