use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::inventory::AdminReply;
use crate::events::{Event, InventoryEvent};
use crate::game::models::inventory::AdminEdit;
use crate::sim::state::Sim;

/// Change one item of any character, online or not. Unlike a player, an admin
/// may do this during a fight.
pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    edit: AdminEdit,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let result = apply(sim, id, &edit);
    let (answer, events) = match result {
        Ok(events) => (Ok(()), events),
        Err(message) => (Err(message), Vec::new()),
    };
    let _ = reply.send(answer);
    Ok(events)
}

fn apply(sim: &mut Sim, id: i64, edit: &AdminEdit) -> Result<Vec<Event>, String> {
    let known = sim
        .store
        .dashboard_character(id)
        .map_err(|error| error.to_string())?;
    if known.is_null() {
        return Err("Character not found.".to_string());
    }
    let online = sim
        .sessions
        .values()
        .any(|session| session.character_id == id);
    let (mut inventory, mut next) = common::copy(sim, id)?;
    if !online && !sim.quests.contains_key(&id) {
        crate::game::services::quest::load(sim, id)?;
    }
    let worn = inventory.bag.equipment();
    next.admin_edit(edit, &sim.catalogs.items)?;
    common::commit(sim, &mut inventory, next, edit.reason(), None)?;
    let mut events = vec![Event::Inventory(InventoryEvent::Changed { id })];
    if online && inventory.bag.equipment() != worn {
        events.push(Event::Inventory(InventoryEvent::EquipmentChanged { id }));
    }
    Ok(events)
}
