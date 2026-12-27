use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::handlers::session::common;
use crate::sim::state::Sim;
use crate::storage::rename::Renamed;

/// Rename a character and its account. Players who are online see the new name
/// at once.
pub(super) fn handle(
    sim: &mut Sim,
    character: i64,
    name: String,
    username: String,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let result = match sim.store.rename(character, &name, &username) {
        Ok(Ok(renamed)) => {
            apply(sim, character, &renamed);
            Ok(json!({
                "ok": true,
                "message": format!("Renamed to {} (@{}).", renamed.name, renamed.username),
            }))
        }
        Ok(Err(message)) => Err(AdminFailure::invalid(message)),
        Err(error) => {
            eprintln!("[admin] renaming character {character}: {error:#}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}

fn apply(sim: &mut Sim, character: i64, new: &Renamed) {
    for info in sim.connections.values_mut() {
        if info.account_id == new.account {
            info.username = new.username.clone();
        }
    }
    for session in sim.sessions.values_mut() {
        if session.account_id == new.account {
            session.username = new.username.clone();
        }
        if session.character_id == character {
            session.character_name = new.name.clone();
            if let Some(original) = &mut session.arena_original {
                original.name = new.name.clone();
            }
        }
    }
    if let Some(hero) = sim.heroes.get_mut(&character) {
        hero.name = new.name.clone();
    }
    if let Some(actor) = sim.combat.actor_mut(character) {
        actor.name = new.name.clone();
    }
    if new.username != new.before {
        relabel(sim, new);
    }
    // This message carries the account name that chat uses.
    let subject = sim
        .sessions
        .values()
        .find(|session| session.character_id == character)
        .cloned();
    if let Some(subject) = subject {
        for viewer in sim.sessions.values() {
            if viewer.expires == 0 && viewer.region == subject.region {
                common::appearance(sim, viewer.conn, viewer.ack, &subject);
            }
        }
    }
}

/// The same change as in the saved bags, for the ones in memory.
fn relabel(sim: &mut Sim, new: &Renamed) {
    let mut touched = Vec::new();
    for (id, inventory) in &mut sim.inventories {
        let bag = &mut inventory.bag;
        let dropped = bag.drops.values_mut().filter_map(|drop| drop.item.as_mut());
        for item in bag
            .slots
            .values_mut()
            .chain(bag.vault.values_mut())
            .chain(dropped)
        {
            if item.crafted_by.as_deref() == Some(new.before.as_str()) {
                item.crafted_by = Some(new.username.clone());
                touched.push(*id);
            }
        }
    }
    for item in sim.chests.values_mut().flat_map(|chest| &mut chest.items) {
        if item.crafted_by.as_deref() == Some(new.before.as_str()) {
            item.crafted_by = Some(new.username.clone());
        }
    }
    for session in sim.sessions.values_mut() {
        if touched.contains(&session.character_id) {
            // The next frame sends the bag again.
            session.bag_rev = -1;
        }
    }
}
