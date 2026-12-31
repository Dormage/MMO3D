use anyhow::Result;
use serde_json::json;

use crate::content::ContentError;
use crate::content::items::GearDraft;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::{CombatEvent, Event};
use crate::game::combat::state::hero as bridge;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    key: String,
    tier: i32,
    draft: GearDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let items = sim.catalogs.items.clone();
    let mut events = Vec::new();
    let result = match items.edit_gear_tier(&key, tier, draft, &sim.catalogs.combat) {
        Ok(()) => {
            // Whoever wears it feels the change at once, also in a fight.
            for (id, hero) in sim.heroes.iter_mut() {
                let Some(inventory) = sim.inventories.get(id) else {
                    continue;
                };
                let mut worn = inventory.bag.equipment().into_values();
                if !worn.any(|item| item.key == key && item.tier == tier) {
                    continue;
                }
                if let Some(actor) = sim.combat.actor(*id) {
                    bridge::sync_to_hero(hero, actor, &sim.combat, &items, sim.tick);
                }
                hero.equip(&inventory.bag, &items, sim.tick as i64);
                events.push(Event::Combat(CombatEvent::EquipmentChanged { actor: *id }));
            }
            // Monsters wear the same items.
            if let Err(error) = crate::game::services::monster_gear::rebuild(sim) {
                eprintln!("[admin] rebuilding monsters after an item edit: {error}");
            }
            Ok(json!({
                "ok": true,
                "message": "Saved. It counts in fights right away. Item cards in the game show it after the next client update.",
            }))
        }
        Err(ContentError::Invalid(message)) => Err(AdminFailure::invalid(message)),
        Err(error) => {
            eprintln!("[admin] saving item definition: {error}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(events)
}
