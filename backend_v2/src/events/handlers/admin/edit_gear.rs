use anyhow::Result;
use serde_json::{Map, Value, json};

use crate::content::ContentError;
use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    key: String,
    tier: i32,
    name: Option<String>,
    stats: Map<String, Value>,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = sim
        .catalogs
        .items
        .edit_gear_tier(&key, tier, name.as_deref(), &stats);
    let result = match outcome {
        Ok(()) => {
            let items = sim.catalogs.items.clone();
            let tick = sim.tick as i64;
            for (id, hero) in sim.heroes.iter_mut() {
                if let Some(inventory) = sim.inventories.get(id) {
                    hero.equip(&inventory.bag, &items, tick);
                }
            }
            // Monsters wear the same items.
            if let Err(error) = crate::game::services::monster_gear::rebuild(sim) {
                eprintln!("[admin] rebuilding monsters after an item edit: {error}");
            }
            Ok(json!({
                "ok": true,
                "message": "Saved item definition to data/equipment.json. Restart clients to refresh their local item names and stats.",
            }))
        }
        Err(ContentError::Invalid(message)) => Err(AdminFailure::invalid(message)),
        Err(error) => {
            eprintln!("[admin] saving item definition: {error}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
