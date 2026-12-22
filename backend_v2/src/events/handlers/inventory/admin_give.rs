use anyhow::Result;

use crate::events::handlers::inventory::common;
use crate::events::inventory::AdminReply;
use crate::events::{Event, InventoryEvent};
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    key: String,
    tier: i32,
    count: i32,
    reply: Option<AdminReply>,
) -> Result<Vec<Event>> {
    let result = (|| -> Result<(), String> {
        let exists = sim
            .store
            .dashboard_character(id)
            .map_err(|error| error.to_string())?;
        if exists.is_null() {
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
        next.admin_give_item(&key, tier, count, &sim.catalogs.items)?;
        common::commit(sim, &mut inventory, next, "admin_give_item", None)?;
        Ok(())
    })();
    match result {
        Ok(()) => {
            if let Some(reply) = reply {
                let _ = reply.send(Ok(()));
            }
            Ok(vec![Event::Inventory(InventoryEvent::Changed { id })])
        }
        Err(message) => {
            if let Some(reply) = reply {
                let _ = reply.send(Err(message));
                Ok(Vec::new())
            } else {
                Err(anyhow::anyhow!(message))
            }
        }
    }
}
