use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::protocol::messages::chest_update::ChestUpdate;
use crate::sim::state::Sim;

use super::common;

/// Runs when the minute is over, when the chest is empty, or when the map
/// editor removed the actor. Leftovers leave the game for good.
pub(super) fn handle(sim: &mut Sim, id: i64) -> Result<Vec<Event>> {
    let Some(chest) = sim.chests.remove(&id) else {
        return Ok(Vec::new());
    };
    let lost: Vec<String> = chest
        .items
        .iter()
        .filter_map(|item| item.instance_id.clone())
        .collect();
    if let Err(error) = sim.store.destroy_items(&lost, "chest_expired") {
        eprintln!("[chest] recording destroyed items: {error:#}");
    }
    let message = if chest.is_empty() {
        ""
    } else {
        "The chest crumbled with everything left inside."
    };
    for hero in &chest.viewers {
        common::send(sim, *hero, &ChestUpdate::Closed { id, message });
    }
    // The population owns the respawn timer, so a chest ends like a monster.
    Ok(vec![Event::Combat(CombatEvent::Defeated {
        actor: id,
        killer: None,
        from_effect: false,
    })])
}
