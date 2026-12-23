use std::collections::HashMap;
use std::sync::Arc;

use anyhow::Result;
use serde_json::Value;

use crate::events::handlers::inventory::market;
use crate::events::handlers::session::common as session_common;
use crate::events::{Event, InventoryEvent, MovementEvent};
use crate::game::models::session::Session;
use crate::game::services::inventory as inventory_service;
use crate::game::services::quest as quest_service;
use crate::game::services::social as social_service;
use crate::game::services::world::Snapshot;
use crate::ids::ConnId;
use crate::protocol::{MessageType, Writer};
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    if tick.is_multiple_of(20) || sim.live.tick() == 0 {
        super::publish_dashboard(sim, tick);
    }
    let mut events = advances(moving, tick);
    if !tick.is_multiple_of(5) || sim.sessions.is_empty() {
        return Ok(events);
    }
    let frame_events: HashMap<String, Arc<Vec<Value>>> = sim
        .frame_events
        .drain()
        .map(|(region, events)| (region, Arc::new(events)))
        .collect();
    let no_events = Arc::new(Vec::new());
    let mut peer_blocks: HashMap<String, PeerBlock> = HashMap::new();
    for session in sim.sessions.values() {
        if session.viewing {
            continue;
        }
        if let Some(snapshot) = sim.world.snapshot(session.character_id) {
            peer_blocks
                .entry(session.region.clone())
                .or_default()
                .push(&snapshot);
        }
    }
    let mut monster_snapshots: HashMap<String, Vec<u8>> = HashMap::new();
    let mut resource_views: HashMap<String, Arc<Vec<Value>>> = HashMap::new();
    let keys: Vec<ConnId> = sim.sessions.keys().copied().collect();
    let mut follow_ups = Vec::new();
    for (index, key) in keys.into_iter().enumerate() {
        let Some(session) = sim.sessions.get(&key) else {
            continue;
        };
        if session.transferring || session.expires != 0 {
            continue;
        }
        let Some(mut session) = sim.sessions.shift_remove(&key) else {
            continue;
        };
        let viewer_peer = if session.viewing {
            sim.world.snapshot(session.character_id)
        } else {
            None
        };
        let block = peer_blocks.get(&session.region);
        let peer_count = block.map_or(0, |block| block.count) + usize::from(viewer_peer.is_some());
        let mut data = Writer::with_capacity(
            15 + block.map_or(0, |block| block.data.len())
                + if viewer_peer.is_some() { 17 } else { 0 },
        );
        data.write_u64(tick);
        data.write_i32(session.character_id as i32);
        data.write_u8(u8::from(session.rejected));
        data.write_u16(peer_count as u16);
        if let Some(block) = block {
            data.write_bytes(block.data.bytes());
        }
        if let Some(peer) = viewer_peer.as_ref() {
            write_peer(&mut data, peer);
        }
        session_common::send(
            sim,
            session.conn,
            session.ack,
            MessageType::EnterWorldSnapshot,
            data.into_bytes(),
        );
        if session.initial && social_service::party_of(sim, session.character_id).is_some() {
            session_common::send(
                sim,
                session.conn,
                session.ack,
                MessageType::SocialUpdate,
                social_service::roster_json(sim, session.character_id).into_bytes(),
            );
        }
        let layout = sim
            .world
            .npcs(&session.region)
            .map(|layout| layout.packet());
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
            session.npc_packet = packet.to_owned();
        }
        if (tick.is_multiple_of(10) || session.initial) && sim.monsters.has_region(&session.region)
        {
            let payload = if let Some(payload) = monster_snapshots.get(&session.region) {
                payload.clone()
            } else {
                let payload = monster_snapshot(sim, &session.region, tick);
                monster_snapshots.insert(session.region.clone(), payload.clone());
                payload
            };
            session_common::send(
                sim,
                session.conn,
                session.ack,
                MessageType::MonsterSnapshot,
                payload,
            );
        }
        let events = frame_events
            .get(&session.region)
            .cloned()
            .unwrap_or_else(|| no_events.clone());
        let has_events = !events.is_empty();
        let replied = sim.combat_replies.contains(&session.region);
        if tick.is_multiple_of(10) || session.initial || replied || has_events {
            let combat_region = crate::game::combat::frame::region_key(&session.region);
            let resources = resource_views
                .entry(combat_region.to_owned())
                .or_insert_with(|| Arc::new(sim.gathering.snapshot_values(combat_region)))
                .clone();
            let frame = crate::game::combat::frame::build_with(
                sim,
                &session.region,
                session.character_id,
                events,
                resources,
            );
            if let Ok(bytes) = serde_json::to_vec(&frame) {
                if bytes.len() <= 48_000 {
                    if !bytes.is_empty() {
                        session_common::send(
                            sim,
                            session.conn,
                            session.ack,
                            MessageType::CombatUpdate,
                            bytes,
                        );
                    }
                } else {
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
            }
            let loot = sim
                .heroes
                .get_mut(&session.character_id)
                .map(|hero| std::mem::replace(&mut hero.loot, false))
                .unwrap_or(false);
            if loot {
                session_common::send_inventory(sim, &mut session, "");
            }
        }
        if session.initial {
            session.initial = false;
            session_common::appearance(sim, session.conn, session.ack, &session);
            if session.match_id.is_none() {
                session_common::send_inventory(sim, &mut session, "");
                market::sync_market(sim, session.character_id, session.conn, session.ack);
            }
            let peers: Vec<Session> = sim
                .sessions
                .values()
                .filter(|peer| {
                    peer.conn != session.conn && peer.region == session.region && !peer.viewing
                })
                .cloned()
                .collect();
            for peer in peers {
                session_common::appearance(sim, session.conn, session.ack, &peer);
                if !session.viewing && peer.expires == 0 {
                    session_common::appearance(sim, peer.conn, peer.ack, &session);
                }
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
                        session_common::send_inventory(sim, &mut session, "");
                        follow_ups.push(Event::Inventory(InventoryEvent::Changed { id }));
                    }
                    Ok(false) => session_common::ground(sim, &mut session, false),
                    Err(error) => eprintln!("[session] expiring drops for character {id}: {error}"),
                }
            } else {
                session_common::ground(sim, &mut session, false);
            }
        }
        let revision = sim
            .inventories
            .get(&session.character_id)
            .map(|inventory| inventory.revision())
            .unwrap_or(-1);
        if session.bag_rev != revision {
            session_common::send_inventory(sim, &mut session, "");
        }
        if let Some(stamp) = quest_service::stamp(sim, session.character_id)
            && session.quest_stamp != stamp
            && let Some(body) = quest_service::view(sim, session.character_id)
        {
            session_common::send(
                sim,
                session.conn,
                session.ack,
                MessageType::QuestUpdate,
                body.into_bytes(),
            );
            session.quest_stamp = stamp;
        }
        sim.sessions.shift_insert(index, key, session);
    }
    sim.combat_replies.clear();
    events.append(&mut follow_ups);
    Ok(events)
}

#[derive(Default)]
struct PeerBlock {
    count: usize,
    data: Writer,
}

impl PeerBlock {
    fn push(&mut self, peer: &Snapshot) {
        write_peer(&mut self.data, peer);
        self.count += 1;
    }
}

fn write_peer(writer: &mut Writer, peer: &Snapshot) {
    writer.write_i32(peer.id as i32);
    writer.write_i32(peer.position.x);
    writer.write_i32(peer.position.height);
    writer.write_i32(peer.position.y);
    writer.write_u8(u8::from(peer.moving));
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

fn monster_snapshot(sim: &Sim, region: &str, tick: u64) -> Vec<u8> {
    let mut picked = Vec::new();
    let mut size = 10_usize;
    for (id, species) in sim.monsters.spawned(region) {
        let Some(actor) = sim.combat.actor(id) else {
            continue;
        };
        let Some(point) = actor.point else {
            continue;
        };
        let entry = 22 + species.len();
        if size + entry > 65_527 {
            break;
        }
        size += entry;
        picked.push((id, actor.target.unwrap_or(0), point, species));
    }
    let mut data = Writer::with_capacity(size);
    data.write_u64(tick);
    data.write_u16(picked.len() as u16);
    for (id, target, point, species) in picked {
        data.write_i32(id as i32);
        data.write_i32(target as i32);
        data.write_i32(point.x);
        data.write_i32(point.height);
        data.write_i32(point.y);
        let _ = data.write_string(&species);
    }
    data.into_bytes()
}
