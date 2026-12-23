use std::collections::HashMap;
use std::sync::Arc;

use anyhow::Result;

use crate::events::handlers::inventory::market;
use crate::events::handlers::session::common as session_common;
use crate::events::{Event, InventoryEvent, MovementEvent};
use crate::game::models::combat::CombatEvent;
use crate::game::models::session::Session;
use crate::game::services::gathering::GatheringState;
use crate::game::services::inventory as inventory_service;
use crate::game::services::quest as quest_service;
use crate::game::services::social as social_service;
use crate::ids::ConnId;
use crate::protocol::NetEncodable;
use crate::protocol::messages::combat_update::encode_combat_frames;
use crate::protocol::messages::enter_world_snapshot::{EnterWorldSnapshot, SnapshotPeers};
use crate::protocol::messages::monster_snapshot::{MonsterEntry, MonsterSnapshot};
use crate::protocol::messages::npc_layout::NpcLayoutMessage;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    if tick.is_multiple_of(20) || sim.live.tick() == 0 {
        super::publish_dashboard(sim, tick);
    }
    let mut events = advances(moving, tick);
    if !tick.is_multiple_of(5) || sim.sessions.is_empty() {
        return Ok(events);
    }
    let frame_events: HashMap<String, Arc<Vec<CombatEvent>>> = sim
        .frame_events
        .drain()
        .map(|(region, events)| (region, Arc::new(events)))
        .collect();
    let no_events = Arc::new(Vec::new());
    let mut peer_blocks: HashMap<String, SnapshotPeers> = HashMap::new();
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
    let mut monster_snapshots: HashMap<String, crate::protocol::EncodedPayload> = HashMap::new();
    let mut npc_payloads: HashMap<String, crate::protocol::EncodedPayload> = HashMap::new();
    let mut resource_views: HashMap<String, Arc<Vec<GatheringState>>> = HashMap::new();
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
        let snapshot = EnterWorldSnapshot {
            tick,
            character_id: session.character_id,
            rejected: session.rejected,
            peers: peer_blocks.get(&session.region),
            viewer: viewer_peer.as_ref(),
        };
        sim.send(session.conn, session.ack, &snapshot);
        if session.initial && social_service::party_of(sim, session.character_id).is_some() {
            let update = social_service::roster_update(sim, session.character_id);
            sim.send(session.conn, session.ack, &update);
        }
        if let Some(layout) = sim.world.npcs(&session.region) {
            if !npc_payloads.contains_key(&session.region) {
                let message = NpcLayoutMessage {
                    region: layout.region(),
                    actors: layout.packet_actors(),
                };
                npc_payloads.insert(session.region.clone(), message.encoded_payload()?);
            }
            let payload = npc_payloads
                .get(&session.region)
                .expect("npc layout payload inserted");
            if session.initial || payload.payload != session.npc_packet {
                sim.send_payload(session.conn, session.ack, payload);
                session.npc_packet = payload.payload.clone();
            }
        }
        if (tick.is_multiple_of(10) || session.initial) && sim.monsters.has_region(&session.region)
        {
            let payload = if let Some(payload) = monster_snapshots.get(&session.region) {
                Some(payload.clone())
            } else {
                let payload = monster_snapshot(sim, &session.region, tick);
                if let Some(payload) = &payload {
                    monster_snapshots.insert(session.region.clone(), payload.clone());
                }
                payload
            };
            if let Some(payload) = payload {
                sim.send_payload(session.conn, session.ack, &payload);
            }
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
                .or_insert_with(|| Arc::new(sim.gathering.snapshot(combat_region)))
                .clone();
            let frame = crate::game::combat::frame::build_with(
                sim,
                &session.region,
                session.character_id,
                events,
                resources,
            );
            match encode_combat_frames(&frame, session.ack) {
                Ok(messages) => {
                    for message in messages {
                        sim.send_encoded(session.conn, message);
                    }
                }
                Err(error) => {
                    eprintln!(
                        "[session] encoding combat frame for character {}: {error}",
                        session.character_id
                    );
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
            && let Some(update) = quest_service::view(sim, session.character_id)
        {
            sim.send(session.conn, session.ack, &update);
            session.quest_stamp = stamp;
        }
        sim.sessions.shift_insert(index, key, session);
    }
    sim.combat_replies.clear();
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

fn monster_snapshot(sim: &Sim, region: &str, tick: u64) -> Option<crate::protocol::EncodedPayload> {
    let mut entries = Vec::new();
    for (id, species) in sim.monsters.spawned(region) {
        let Some(actor) = sim.combat.actor(id) else {
            continue;
        };
        let Some(point) = actor.point else {
            continue;
        };
        entries.push(MonsterEntry {
            id,
            target: actor.target.unwrap_or(0),
            point,
            species: species.to_string(),
        });
    }
    let message = MonsterSnapshot { tick, entries };
    match message.encoded_payload() {
        Ok(payload) => Some(payload),
        Err(error) => {
            eprintln!("[session] encoding monster snapshot for {region}: {error}");
            None
        }
    }
}
