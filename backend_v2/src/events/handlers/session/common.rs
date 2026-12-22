//! Session packet builders shared by the session handlers.

use anyhow::{Context, Result};

use crate::events::handlers::inventory::common as inventory_common;
use crate::events::session::ClientReply;
use crate::game::models::inventory::Bag;
use crate::game::models::session::Session;
use crate::game::services::inventory as inventory_service;
use crate::ids::ConnId;
use crate::protocol::{MessageType, Packet, Writer};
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
    let mut data = Writer::new();
    data.write_string(message)?;
    data.write_u8(heroes.len() as u8);
    for hero in &heroes {
        data.write_i32(hero.id as i32);
        data.write_string(&hero.name)?;
        data.write_u8(crate::content::regions::code(&hero.region));
        let gear = Bag::preview(hero.inventory.as_deref(), &sim.catalogs.items)
            .map_err(anyhow::Error::msg)
            .with_context(|| format!("previewing inventory for character {}", hero.id))?;
        data.write_u8(gear.len() as u8);
        for (slot, item) in gear {
            data.write_string(&slot)?;
            data.write_string(&item.key)?;
            data.write_u8(item.tier as u8);
        }
    }
    if heroes.iter().any(|hero| hero.look != 0) {
        for hero in &heroes {
            data.write_i32(hero.look);
        }
    }
    send(
        sim,
        conn,
        sequence,
        MessageType::CharacterList,
        data.into_bytes(),
    );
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
    let mut data = Writer::new();
    data.write_u8(crate::content::regions::code(&session.region));
    for point in [position, gate, approach] {
        data.write_i32(point.x);
        data.write_i32(point.height);
        data.write_i32(point.y);
    }
    send(
        sim,
        session.conn,
        session.ack,
        MessageType::ZoneUpdate,
        data.into_bytes(),
    );
    Ok(())
}

/// Send a fresh inventory snapshot, update the cache, and refresh ground drops.
pub(crate) fn send_inventory(sim: &Sim, session: &mut Session, message: &str) {
    if session.expires == 0 {
        inventory_common::send_snapshot(
            sim,
            session.character_id,
            ClientReply {
                conn: session.conn,
                sequence: session.ack,
            },
            message,
        );
    }
    session.bag_rev = sim
        .inventories
        .get(&session.character_id)
        .map(|inventory| inventory.revision())
        .unwrap_or(-1);
    ground(sim, session, true);
}

/// Send the nearby ground-drop ids when they changed, or when forced.
pub(crate) fn ground(sim: &Sim, session: &mut Session, force: bool) {
    let Some(inventory) = sim.inventories.get(&session.character_id) else {
        return;
    };
    let ids = inventory_service::nearby(sim, session.character_id, &inventory.bag.drops);
    if !force && ids == session.nearby {
        return;
    }
    session.nearby = ids.clone();
    if session.expires != 0 {
        return;
    }
    let body = serde_json::to_string(&ids).unwrap_or_else(|_| "[]".to_string());
    send(
        sim,
        session.conn,
        session.ack,
        MessageType::GroundUpdate,
        body.into_bytes(),
    );
}

/// Broadcast one hero's worn gear and look, matching Java `appearance`.
pub(crate) fn appearance(sim: &Sim, viewer: ConnId, sequence: u16, subject: &Session) {
    let slots = sim
        .inventories
        .get(&subject.character_id)
        .map(|inventory| inventory.bag.equipment())
        .unwrap_or_default();
    let body = serde_json::json!({
        "id": subject.character_id,
        "username": subject.username,
        "slots": slots,
        "look": subject.look,
    });
    send(
        sim,
        viewer,
        sequence,
        MessageType::EquipmentUpdate,
        body.to_string().into_bytes(),
    );
}

#[allow(dead_code)] // Consumed by the travel event handler.
pub(crate) fn zone_error(sim: &Sim, conn: ConnId, sequence: u16, message: &str) {
    let mut data = Writer::new();
    data.write_u8(0);
    if data.write_string(message).is_err() {
        return;
    }
    send(
        sim,
        conn,
        sequence,
        MessageType::ZoneUpdate,
        data.into_bytes(),
    );
}

pub(crate) fn send(sim: &Sim, conn: ConnId, sequence: u16, kind: MessageType, body: Vec<u8>) {
    match Packet::new(sequence, kind, body) {
        Ok(packet) => {
            sim.send(conn, packet);
        }
        Err(error) => {
            eprintln!("[session] building {kind:?} packet: {error}");
        }
    }
}
