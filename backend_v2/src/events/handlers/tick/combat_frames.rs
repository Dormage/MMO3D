use std::collections::HashMap;

use anyhow::Result;

use crate::events::handlers::inventory::common as inventory_common;
use crate::events::handlers::session::common as session_common;
use crate::events::session::ClientReply;
use crate::events::{Event, InventoryEvent, MovementEvent};
use crate::game::models::session::Session;
use crate::game::services::battle;
use crate::game::services::inventory as inventory_service;
use crate::game::services::world::Snapshot;
use crate::ids::ConnId;
use crate::protocol::{MessageType, Writer};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    if tick.is_multiple_of(20) || sim.live.tick() == 0 {
        super::publish_dashboard(sim, tick);
    }
    if sim.sessions.is_empty() {
        return Ok(advances(moving, tick));
    }
    let mut regions: HashMap<String, Vec<Snapshot>> = HashMap::new();
    for session in sim.sessions.values() {
        if let Some(snapshot) = sim.world.snapshot(session.character_id) {
            regions
                .entry(session.region.clone())
                .or_default()
                .push(snapshot);
        }
    }
    let keys: Vec<ConnId> = sim.sessions.keys().copied().collect();
    let mut follow_ups = Vec::new();
    for key in keys {
        let Some(mut session) = sim.sessions.remove(&key) else {
            continue;
        };
        if session.transferring || session.expires != 0 {
            sim.sessions.insert(key, session);
            continue;
        }
        let peers = regions.get(&session.region).cloned().unwrap_or_default();
        let mut data = Writer::with_capacity(15 + peers.len() * 17);
        data.write_u64(tick);
        data.write_i32(session.character_id as i32);
        data.write_u8(u8::from(session.rejected));
        data.write_u16(peers.len() as u16);
        for peer in &peers {
            data.write_i32(peer.id as i32);
            data.write_i32(peer.position.x);
            data.write_i32(peer.position.height);
            data.write_i32(peer.position.y);
            data.write_u8(u8::from(peer.moving));
        }
        session_common::send(
            sim,
            session.conn,
            session.ack,
            MessageType::EnterWorldSnapshot,
            data.into_bytes(),
        );
        let layout = sim
            .world
            .npcs(&session.region)
            .map(|layout| layout.packet().to_string());
        if let Some(packet) = layout
            && (session.initial || packet != session.npc_packet)
        {
            session_common::send(
                sim,
                session.conn,
                session.ack,
                MessageType::NpcLayout,
                packet.as_bytes().to_vec(),
            );
            session.npc_packet = packet;
        }
        let has_events = sim
            .battles
            .regions
            .get(&session.region)
            .is_some_and(|battle| !battle.events.is_empty());
        if tick.is_multiple_of(10) || session.initial || has_events {
            if let Some(frame) = battle::frame_for(sim, &session.region, session.character_id)
                && let Ok(body) = serde_json::to_string(&frame)
            {
                let bytes = body.as_bytes();
                let mut offset = 0;
                while offset < bytes.len() {
                    let end = (offset + 48_000).min(bytes.len());
                    let kind = if end == bytes.len() {
                        MessageType::CombatUpdate
                    } else {
                        MessageType::CombatFragment
                    };
                    session_common::send(
                        sim,
                        session.conn,
                        session.ack,
                        kind,
                        bytes[offset..end].to_vec(),
                    );
                    offset = end;
                }
            }
            let loot = sim
                .heroes
                .get_mut(&session.character_id)
                .map(|hero| std::mem::replace(&mut hero.loot, false))
                .unwrap_or(false);
            if loot {
                send_inventory(sim, &mut session, "");
            }
        }
        if session.initial {
            session.initial = false;
            session_common::appearance(sim, session.conn, session.ack, &session);
            send_inventory(sim, &mut session, "");
            let peers: Vec<Session> = sim
                .sessions
                .values()
                .filter(|peer| {
                    peer.conn != session.conn
                        && peer.region == session.region
                        && peer.expires == 0
                        && !peer.transferring
                })
                .cloned()
                .collect();
            for peer in peers {
                session_common::appearance(sim, session.conn, session.ack, &peer);
                session_common::appearance(sim, peer.conn, peer.ack, &session);
            }
        } else if tick.is_multiple_of(15) {
            let id = session.character_id;
            let expired = sim.inventories.get(&id).is_some_and(|inventory| {
                inventory
                    .bag
                    .drops
                    .values()
                    .any(|drop| drop.expires <= sim.now_ms)
            });
            if expired {
                match inventory_service::expire(sim, id) {
                    Ok(true) => {
                        send_inventory(sim, &mut session, "");
                        follow_ups.push(Event::Inventory(InventoryEvent::Changed { id }));
                    }
                    Ok(false) => ground(sim, &mut session, false),
                    Err(error) => eprintln!("[session] expiring drops for character {id}: {error}"),
                }
            } else {
                ground(sim, &mut session, false);
            }
        }
        let revision = sim
            .inventories
            .get(&session.character_id)
            .map(|inventory| inventory.revision())
            .unwrap_or(-1);
        if session.bag_rev != revision {
            send_inventory(sim, &mut session, "");
        }
        sim.sessions.insert(key, session);
    }
    battle::clear_events(sim);
    let mut events = advances(moving, tick);
    events.append(&mut follow_ups);
    Ok(events)
}

fn advances(moving: Vec<i64>, tick: u64) -> Vec<Event> {
    moving
        .into_iter()
        .map(|id| {
            Event::Movement(MovementEvent::Advance {
                id,
                tick: tick.saturating_sub(1) as i64,
            })
        })
        .collect()
}

fn send_inventory(sim: &Sim, session: &mut Session, message: &str) {
    inventory_common::send_snapshot(
        sim,
        session.character_id,
        ClientReply {
            conn: session.conn,
            sequence: session.ack,
        },
        message,
    );
    session.bag_rev = sim
        .inventories
        .get(&session.character_id)
        .map(|inventory| inventory.revision())
        .unwrap_or(-1);
    ground(sim, session, true);
}

fn ground(sim: &Sim, session: &mut Session, force: bool) {
    let Some(inventory) = sim.inventories.get(&session.character_id) else {
        return;
    };
    let ids = inventory_service::nearby(sim, session.character_id, &inventory.bag.drops);
    if !force && ids == session.nearby {
        return;
    }
    session.nearby = ids.clone();
    let body = serde_json::to_string(&ids).unwrap_or_else(|_| "[]".to_string());
    session_common::send(
        sim,
        session.conn,
        session.ack,
        MessageType::GroundUpdate,
        body.into_bytes(),
    );
}
