use std::collections::HashSet;

use anyhow::Result;
use serde_json::{Map, Value};

use crate::content::ContentError;
use crate::content::quests::Refs;
use crate::content::regions;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::Event;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: String,
    quest: Option<Map<String, Value>>,
    revision: i32,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let active = match sim.store.active_quest_players(&id) {
        Ok(active) => active,
        Err(error) => {
            eprintln!("[admin] counting active players for quest {id}: {error:#}");
            let _ = reply.send(Err(AdminFailure::internal("dashboard request failed")));
            return Ok(Vec::new());
        }
    };
    let mut npcs = HashSet::new();
    for region in regions::ALL {
        if let Some(layout) = sim.world.npcs(region) {
            for row in layout.rows() {
                npcs.insert(format!("{region}:{}", row.id));
            }
        }
    }
    let refs = Refs {
        npcs,
        items: sim.catalogs.items.quest_item_keys().into_iter().collect(),
        monsters: sim.catalogs.monsters.models().keys().cloned().collect(),
    };
    let outcome = sim
        .catalogs
        .quests
        .save_quest(&id, quest.as_ref(), revision, &refs, active);
    let result = match outcome {
        Ok(saved) => Ok(serde_json::to_value(saved).unwrap_or_else(|_| Value::Null)),
        Err(ContentError::Invalid(message)) => Err(AdminFailure::invalid(message)),
        Err(error) => {
            eprintln!("[admin] saving quest {id}: {error}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
