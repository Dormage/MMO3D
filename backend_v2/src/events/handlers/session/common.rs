//! Session packet builders shared by the session handlers.

use anyhow::{Context, Result};

use crate::events::handlers::inventory::common as inventory_common;
use crate::events::session::ClientReply;
use crate::game::models::inventory::Bag;
use crate::game::models::session::Session;
use crate::game::services::inventory as inventory_service;
use crate::ids::ConnId;
use crate::protocol::messages::character_list::{
    CharacterList, CharacterListHero, GOLD_SINCE_BUILD, GearPiece,
};
use crate::protocol::messages::equipment_update::EquipmentUpdate;
use crate::protocol::messages::ground_update::GroundUpdate;
use crate::protocol::messages::login_response::LoginResponse;
use crate::protocol::messages::zone_update::ZoneUpdate;
use crate::sim::state::{ConnectionState, Sim};

/// Gate a lobby login/register request the same way Java's `lobby` does.
/// Returns false when the connection was disconnected.
pub(super) fn admit_credentials(sim: &mut Sim, conn: ConnId) -> bool {
    let connected = sim
        .connections
        .get(&conn)
        .is_some_and(|info| info.state == ConnectionState::Connected)
        && !sim.sessions.contains_key(&conn);
    if !connected {
        sim.disconnect(conn);
        return false;
    }
    if !sim.pending_logins.insert(conn) {
        sim.disconnect(conn);
        return false;
    }
    true
}

/// Refuse a login or registration from a client that no longer works with this
/// server. Every client shows this message, also those from before versions.
pub(super) fn outdated(sim: &mut Sim, conn: ConnId, sequence: u16) -> bool {
    let build = sim.connections.get(&conn).map_or(0, |info| info.build);
    if build >= sim.oldest_client {
        return false;
    }
    let message = if build > 0 {
        "This version is too old. Restart the game to update."
    } else {
        "This version is too old. Download the game again at mmobpg.invoid.si"
    };
    let response = LoginResponse {
        success: false,
        message: message.to_string(),
        tick: sim.tick,
    };
    sim.send(conn, sequence, &response);
    true
}

/// True when the connection has an in-world session waiting for its new scene.
pub(super) fn ignore_transferring(sim: &Sim, conn: ConnId) -> bool {
    sim.sessions
        .get(&conn)
        .is_some_and(|session| session.transferring)
}

/// Return the character for an in-world connection. A transferring session is
/// ignored; a connection without a session is disconnected, matching Java
/// falling through the lobby parser.
pub(super) fn in_world(sim: &mut Sim, conn: ConnId) -> Option<i64> {
    match sim.sessions.get(&conn) {
        Some(session) if session.transferring => None,
        Some(session) => Some(session.character_id),
        None => {
            sim.disconnect(conn);
            None
        }
    }
}

/// Java's defeated gate checks the live hero's hit points before most world
/// requests. A missing hero is treated as unavailable.
pub(crate) fn defeated(sim: &Sim, id: i64) -> bool {
    if let Some(actor) = sim.combat.actor(id) {
        return actor.dead || actor.hp <= 0;
    }
    sim.heroes.get(&id).is_none_or(|hero| hero.unit.hp <= 0)
}

/// Java `PlayerStore.authenticate` input check before touching PBKDF2.
pub(super) fn valid_credentials(username: &str, password: &str) -> bool {
    crate::storage::store::valid_name(username)
        && !password.trim().is_empty()
        && password.encode_utf16().count() <= 128
}

/// Send a `CHARACTER_LIST` packet. The caller has already authorized the
/// connection and knows the account.
pub(super) fn roster(
    sim: &Sim,
    conn: ConnId,
    sequence: u16,
    account_id: i64,
    message: &str,
) -> Result<()> {
    let heroes = sim.store.roster(account_id)?;
    let mut entries = Vec::with_capacity(heroes.len());
    for hero in &heroes {
        let (gear, gold) = Bag::preview(hero.inventory.as_deref())
            .map_err(anyhow::Error::msg)
            .with_context(|| format!("previewing inventory for character {}", hero.id))?;
        entries.push(CharacterListHero {
            id: hero.id as i32,
            name: hero.name.clone(),
            region: crate::content::regions::code(&hero.region),
            gear: gear
                .into_iter()
                .map(|(slot, item)| GearPiece {
                    slot,
                    key: item.key,
                    tier: item.tier as u8,
                })
                .collect(),
            look: hero.look,
            gold,
        });
    }
    let message = CharacterList {
        message: message.to_string(),
        heroes: entries,
        include_gold: sim
            .connections
            .get(&conn)
            .is_some_and(|info| info.build >= GOLD_SINCE_BUILD),
    };
    sim.send(conn, sequence, &message);
    Ok(())
}

/// Build and send a successful `ZONE_UPDATE` for the session's current region.
pub(super) fn zone(sim: &Sim, session: &Session) -> Result<()> {
    let gate = sim
        .world
        .portal(&session.region)
        .with_context(|| format!("missing portal for {}", session.region))?;
    let approach = sim
        .world
        .approach(&session.region)
        .with_context(|| format!("missing approach for {}", session.region))?;
    let position = sim
        .world
        .snapshot(session.character_id)
        .with_context(|| format!("missing snapshot for character {}", session.character_id))?
        .position;
    let message = ZoneUpdate::Ready {
        region: crate::content::regions::code(&session.region),
        position,
        gate,
        approach,
    };
    sim.send(session.conn, session.ack, &message);
    Ok(())
}

/// Send a fresh inventory snapshot, update the cache, and refresh ground drops.
pub(crate) fn send_inventory(
    sim: &Sim,
    conn: ConnId,
    sequence: u16,
    character_id: i64,
    expires: u64,
    message: &str,
    nearby: &mut Vec<i64>,
) -> i64 {
    if expires == 0 {
        inventory_common::send_snapshot(sim, character_id, ClientReply { conn, sequence }, message);
    }
    let revision = sim
        .inventories
        .get(&character_id)
        .map(|inventory| inventory.revision())
        .unwrap_or(-1);
    ground(sim, conn, sequence, character_id, expires, true, nearby);
    revision
}

/// Send the nearby ground-drop ids when they changed, or when forced.
pub(crate) fn ground(
    sim: &Sim,
    conn: ConnId,
    sequence: u16,
    character_id: i64,
    expires: u64,
    force: bool,
    nearby: &mut Vec<i64>,
) {
    let Some(inventory) = sim.inventories.get(&character_id) else {
        return;
    };
    let ids = inventory_service::nearby(sim, character_id, &inventory.bag.drops);
    if !force && ids == *nearby {
        return;
    }
    *nearby = ids.clone();
    if expires != 0 {
        return;
    }
    sim.send(conn, sequence, &GroundUpdate(ids));
}

/// Broadcast one hero's worn gear and look, matching Java `appearance`.
pub(crate) fn appearance(sim: &Sim, viewer: ConnId, sequence: u16, subject: &Session) {
    let slots = sim
        .inventories
        .get(&subject.character_id)
        .map(|inventory| inventory.bag.equipment())
        .unwrap_or_default();
    let message = EquipmentUpdate {
        id: subject.character_id,
        username: &subject.username,
        slots: &slots,
        look: subject.look,
    };
    sim.send(viewer, sequence, &message);
}

#[allow(dead_code)] // Consumed by the travel event handler.
pub(crate) fn zone_error(sim: &Sim, conn: ConnId, sequence: u16, message: &str) {
    let message = ZoneUpdate::Error {
        message: message.to_string(),
    };
    sim.send(conn, sequence, &message);
}
