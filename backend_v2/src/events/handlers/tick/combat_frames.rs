use std::collections::HashMap;
use std::hash::{DefaultHasher, Hash, Hasher};
use std::sync::Arc;

use anyhow::Result;

use crate::events::handlers::inventory::market;
use crate::events::handlers::session::common as session_common;
use crate::events::{Event, InventoryEvent, MovementEvent};
use crate::game::combat::frame;
use crate::game::models::combat::CombatEvent;
use crate::game::models::nav::Point;
use crate::game::models::npc::NpcLayout;
use crate::game::models::session::Session;
use crate::game::services::gathering::GatheringState;
use crate::game::services::inventory as inventory_service;
use crate::game::services::quest as quest_service;
use crate::game::services::social as social_service;
use crate::ids::ConnId;
use crate::protocol::NetEncodable;
use crate::protocol::messages::calm_monsters::{self, CalmMonsters};
use crate::protocol::messages::combat_update::{combat_signature, encode_combat_frames_with};
use crate::protocol::messages::enter_world_snapshot::{
    EnterWorldSnapshot, EntityPositionCorrection, SnapshotPeers,
};
use crate::protocol::messages::item_rules::ItemRules;
use crate::protocol::messages::monster_snapshot::{MonsterEntry, MonsterSnapshot};
use crate::protocol::messages::monster_tiers::MonsterTiers;
use crate::protocol::messages::music_layout::{self, MusicLayout};
use crate::protocol::messages::npc_layout::{
    CONTACTS_SINCE_BUILD, NpcActor, NpcLayoutMessage, drawn_since,
};
use crate::protocol::messages::roster::Roster;
use crate::protocol::messages::safe_zones::{self, SafeZones};
use crate::protocol::messages::social_update::SocialUpdate;
use crate::protocol::messages::teleport_layout::TeleportLayout;
use crate::sim::state::Sim;
use crate::storage::store::GM;

/// Safety-net resend for a session whose combat state has not changed. The
/// ten-tick state build still catches timers and duration-based changes.
const COMBAT_HEARTBEAT_TICKS: u64 = 500;

/// Full regional monster roster cadence. The client interpolates between
/// snapshots and its stride grace covers the short hold at five hertz.
const MONSTER_SNAPSHOT_TICKS: u64 = 20;

/// On maps with more living monsters, every player gets the closest ones only.
/// One message has room for about 2,000.
const MONSTERS_SENT: usize = 512;

/// The NPCs that a client of this build has models for.
fn actors_for(layout: &NpcLayout, build: i32) -> Vec<NpcActor> {
    let mut actors = layout.packet_actors().to_vec();
    actors.retain(|actor| {
        let scenery = layout.actor(actor.id).is_none();
        build >= drawn_since(&actor.key, scenery)
    });
    actors
}

pub(super) fn handle(sim: &mut Sim, tick: u64, moving: Vec<i64>) -> Result<Vec<Event>> {
    super::publish_dashboard(sim, tick);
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
    let mut safe_payloads: HashMap<String, crate::protocol::EncodedPayload> = HashMap::new();
    let mut crowds: HashMap<String, Vec<MonsterEntry>> = HashMap::new();
    let mut npc_payloads: HashMap<(String, i32), crate::protocol::EncodedPayload> = HashMap::new();
    let mut resource_views: HashMap<String, Arc<Vec<GatheringState>>> = HashMap::new();
    let mut resource_signatures: HashMap<String, u64> = HashMap::new();
    let mut rosters: HashMap<String, Option<Arc<Roster>>> = HashMap::new();
    let no_resources: Arc<Vec<GatheringState>> = Arc::new(Vec::new());
    let keys: Vec<ConnId> = sim.sessions.keys().copied().collect();
    let mut frame_regions: Vec<String> = Vec::new();
    for key in &keys {
        let Some(session) = sim.sessions.get(key) else {
            continue;
        };
        if session.transferring || session.expires != 0 {
            continue;
        }
        let region = frame::region_key(&session.region);
        if !frame_regions.iter().any(|needed| needed == region) {
            frame_regions.push(region.to_string());
        }
    }
    let mut actors_by_region: HashMap<&str, Vec<i64>> = HashMap::with_capacity(frame_regions.len());
    for (id, actor) in &sim.combat.actors {
        let Some(region) = actor.region.as_deref() else {
            continue;
        };
        let Some(needed) = frame_regions
            .iter()
            .find(|needed| needed.as_str() == region)
        else {
            continue;
        };
        actors_by_region
            .entry(needed.as_str())
            .or_default()
            .push(*id);
    }
    let mut follow_ups = Vec::new();
    for key in keys {
        let (
            conn,
            ack,
            character_id,
            region,
            viewing,
            rejected,
            match_id,
            expires,
            mut initial,
            mut combat_hash,
            mut resource_hash,
            mut bag_rev,
            mut nearby,
            quest_stamp,
        ) = {
            let Some(session) = sim.sessions.get_mut(&key) else {
                continue;
            };
            if session.transferring || session.expires != 0 {
                continue;
            }
            (
                session.conn,
                session.ack,
                session.character_id,
                session.region.clone(),
                session.viewing,
                session.rejected,
                session.match_id,
                session.expires,
                session.initial,
                session.combat_hash,
                session.resource_hash,
                session.bag_rev,
                std::mem::take(&mut session.nearby),
                std::mem::take(&mut session.quest_stamp),
            )
        };
        let mut npc_packet: Option<Vec<u8>> = None;
        let mut quest_stamp_update: Option<String> = None;
        let viewer_peer = if viewing {
            sim.world.snapshot(character_id)
        } else {
            None
        };
        let snapshot = EnterWorldSnapshot {
            tick,
            character_id,
            rejected,
            peers: peer_blocks.get(&region),
            viewer: viewer_peer.as_ref(),
        };
        // The join frame is EnterWorldSnapshot. Later five-tick frames carry
        // the same movement state under EntityPositionCorrection.
        if initial {
            sim.send(conn, ack, &snapshot);
        } else {
            sim.send(conn, ack, &EntityPositionCorrection { snapshot });
        }
        if initial {
            // The client keeps free camera and key walking to game masters.
            let gm = sim.store.role(character_id)? == GM;
            sim.send(conn, ack, &SocialUpdate::Account { gm });
        }
        if initial && social_service::party_of(sim, character_id).is_some() {
            let update = social_service::roster_update(sim, character_id);
            sim.send(conn, ack, &update);
        }
        let tiers = sim.catalogs.combat.roster().revision();
        if sim
            .sessions
            .get(&key)
            .and_then(|session| session.tier_revision)
            .is_some_and(|sent| sent != tiers)
        {
            sim.send(conn, ack, &MonsterTiers(sim.catalogs.combat.roster()));
            if let Some(session) = sim.sessions.get_mut(&key) {
                session.tier_revision = Some(tiers);
            }
        }
        let rules = sim.catalogs.items.rules_revision();
        if let Some(session) = sim.sessions.get_mut(&key)
            && session.rules_revision.is_some_and(|sent| sent != rules)
        {
            session.rules_revision = Some(rules);
            sim.send(conn, ack, &ItemRules(&sim.catalogs.items));
        }
        let version = sim.world.teleports().version();
        let knows_teleports = sim
            .connections
            .get(&conn)
            .is_some_and(|info| info.build > 0);
        if knows_teleports
            && sim
                .sessions
                .get(&key)
                .is_some_and(|session| initial || session.teleports != version)
        {
            sim.send(conn, ack, &TeleportLayout(sim.world.teleports()));
            if let Some(session) = sim.sessions.get_mut(&key) {
                session.teleports = version;
            }
        }
        let build = sim.connections.get(&conn).map_or(0, |info| info.build);
        let songs = sim.music.version();
        if build >= music_layout::SINCE_BUILD
            && let Some(session) = sim.sessions.get_mut(&key)
            && (initial || session.music != songs)
        {
            session.music = songs;
            sim.send(conn, ack, &MusicLayout(&sim.music));
        }
        if build >= safe_zones::SINCE_BUILD
            && let Some(layout) = sim.world.safe_layout(&region)
        {
            if !safe_payloads.contains_key(&region) {
                let message = SafeZones {
                    region: &region,
                    layout,
                };
                safe_payloads.insert(region.clone(), message.encoded_payload()?);
            }
            let payload = &safe_payloads[&region];
            let sent = |session: &Session| !initial && session.safe_packet == payload.payload;
            if !sim.sessions.get(&key).is_some_and(sent) {
                sim.send_payload(conn, ack, payload);
                if let Some(session) = sim.sessions.get_mut(&key) {
                    session.safe_packet = payload.payload.clone();
                }
            }
        }
        if build >= calm_monsters::SINCE_BUILD
            && let Some((revision, species)) = sim.monsters.calm(&region)
            && let Some(session) = sim.sessions.get_mut(&key)
            && (initial || session.calm.0 != region || session.calm.1 != revision)
        {
            session.calm = (region.clone(), revision.to_string());
            let message = CalmMonsters {
                region: &region,
                species,
            };
            let payload = message.encoded_payload()?;
            sim.send_payload(conn, ack, &payload);
        }
        if let Some(layout) = sim.world.npcs(&region) {
            // Older clients lack the models of some characters.
            let cache_key = (region.clone(), build.min(CONTACTS_SINCE_BUILD));
            if !npc_payloads.contains_key(&cache_key) {
                let actors = actors_for(layout, build);
                let message = NpcLayoutMessage {
                    region: layout.region(),
                    actors: &actors,
                };
                npc_payloads.insert(cache_key.clone(), message.encoded_payload()?);
            }
            let payload = &npc_payloads[&cache_key];
            let layout_changed = initial
                || sim
                    .sessions
                    .get(&key)
                    .is_some_and(|session| payload.payload != session.npc_packet);
            if layout_changed {
                sim.send_payload(conn, ack, payload);
                npc_packet = Some(payload.payload.clone());
            }
        }
        if (tick.is_multiple_of(MONSTER_SNAPSHOT_TICKS) || initial)
            && (sim.monsters.has_region(&region) || region.starts_with("arena-"))
        {
            let payload = if let Some(payload) = monster_snapshots.get(&region) {
                Some(payload.clone())
            } else {
                let entries = crowds
                    .entry(region.clone())
                    .or_insert_with(|| monster_entries(sim, &region));
                if entries.len() > MONSTERS_SENT {
                    let around = sim.world.position(character_id);
                    monster_snapshot(closest(entries, around), &region, tick)
                } else {
                    let payload = monster_snapshot(entries.clone(), &region, tick);
                    if let Some(payload) = &payload {
                        monster_snapshots.insert(region.clone(), payload.clone());
                    }
                    payload
                }
            };
            if let Some(payload) = payload {
                sim.send_payload(conn, ack, &payload);
            }
        }
        let events_for_viewer = frame_events
            .get(&region)
            .cloned()
            .unwrap_or_else(|| no_events.clone());
        let has_events = !events_for_viewer.is_empty();
        let replied = sim.combat_replies.contains(&conn);
        if tick.is_multiple_of(10) || initial || replied || has_events {
            let combat_region = frame::region_key(&region);
            let resources = resource_views
                .entry(combat_region.to_owned())
                .or_insert_with(|| Arc::new(sim.gathering.snapshot(combat_region)))
                .clone();
            let region_resource_hash = *resource_signatures
                .entry(combat_region.to_owned())
                .or_insert_with(|| resource_signature(resources.as_slice()));
            let include_resources = initial || resource_hash != Some(region_resource_hash);
            let frame_resources = if include_resources {
                resources
            } else {
                no_resources.clone()
            };
            let frame_actors = actors_by_region
                .get(combat_region)
                .map(Vec::as_slice)
                .unwrap_or(&[]);
            // Arena maps hold several matches at once, so those stay per viewer.
            let roster = if combat_region == "arena" {
                None
            } else {
                rosters
                    .entry(combat_region.to_owned())
                    .or_insert_with(|| {
                        frame::roster(sim, combat_region, frame_actors)
                            .map(Arc::new)
                            .ok()
                    })
                    .clone()
            };
            let frame = match roster {
                Some(roster) => frame::build_shared(
                    sim,
                    &region,
                    character_id,
                    events_for_viewer,
                    frame_resources,
                    roster,
                ),
                None => frame::build_with(
                    sim,
                    &region,
                    character_id,
                    events_for_viewer,
                    frame_resources,
                    frame_actors,
                ),
            };
            let has_message = !frame.message.is_empty();
            let signature = match combat_signature(&frame) {
                Ok(value) => Some(value),
                Err(error) => {
                    eprintln!(
                        "[session] signing combat frame for character {character_id}: {error}"
                    );
                    None
                }
            };
            let state_changed = signature.is_none_or(|value| combat_hash != Some(value));
            let send_frame = initial
                || replied
                || has_events
                || has_message
                || state_changed
                || include_resources
                || tick.is_multiple_of(COMBAT_HEARTBEAT_TICKS);
            if send_frame {
                match encode_combat_frames_with(&frame, ack, include_resources) {
                    Ok(messages) => {
                        for message in messages {
                            sim.send_encoded(conn, message);
                        }
                        if let Some(value) = signature {
                            combat_hash = Some(value);
                        }
                        if include_resources {
                            resource_hash = Some(region_resource_hash);
                        }
                    }
                    Err(error) => {
                        eprintln!(
                            "[session] encoding combat frame for character {character_id}: {error}"
                        );
                    }
                }
            }
            let loot = sim
                .heroes
                .get_mut(&character_id)
                .map(|hero| std::mem::replace(&mut hero.loot, false))
                .unwrap_or(false);
            if loot {
                bag_rev = session_common::send_inventory(
                    sim,
                    conn,
                    ack,
                    character_id,
                    expires,
                    "",
                    &mut nearby,
                );
            }
        }
        if initial {
            initial = false;
            if let Some(subject) = sim.sessions.get(&key) {
                session_common::appearance(sim, conn, ack, subject);
            }
            if match_id.is_none() {
                bag_rev = session_common::send_inventory(
                    sim,
                    conn,
                    ack,
                    character_id,
                    expires,
                    "",
                    &mut nearby,
                );
                market::sync_market(sim, character_id, conn, ack);
            }
            let peer_conns: Vec<ConnId> = sim
                .sessions
                .values()
                .filter(|peer| peer.conn != conn && peer.region == region && !peer.viewing)
                .map(|peer| peer.conn)
                .collect();
            for peer_conn in peer_conns {
                let Some(peer) = sim.sessions.get(&peer_conn) else {
                    continue;
                };
                session_common::appearance(sim, conn, ack, peer);
                if !viewing
                    && peer.expires == 0
                    && let Some(subject) = sim.sessions.get(&key)
                {
                    session_common::appearance(sim, peer.conn, peer.ack, subject);
                }
            }
        } else if tick.is_multiple_of(15) {
            let expired = sim.inventories.get(&character_id).is_some_and(|inventory| {
                inventory
                    .bag
                    .drops
                    .values()
                    .any(|drop| drop.expires <= sim.now_ms)
            });
            if expired {
                match inventory_service::expire(sim, character_id) {
                    Ok(true) => {
                        bag_rev = session_common::send_inventory(
                            sim,
                            conn,
                            ack,
                            character_id,
                            expires,
                            "",
                            &mut nearby,
                        );
                        follow_ups.push(Event::Inventory(InventoryEvent::Changed {
                            id: character_id,
                        }));
                    }
                    Ok(false) => session_common::ground(
                        sim,
                        conn,
                        ack,
                        character_id,
                        expires,
                        false,
                        &mut nearby,
                    ),
                    Err(error) => {
                        eprintln!("[session] expiring drops for character {character_id}: {error}")
                    }
                }
            } else {
                session_common::ground(sim, conn, ack, character_id, expires, false, &mut nearby);
            }
        }
        let revision = sim
            .inventories
            .get(&character_id)
            .map(|inventory| inventory.revision())
            .unwrap_or(-1);
        if bag_rev != revision {
            bag_rev = session_common::send_inventory(
                sim,
                conn,
                ack,
                character_id,
                expires,
                "",
                &mut nearby,
            );
        }
        if let Some(stamp) = quest_service::stamp(sim, character_id)
            && quest_stamp != stamp
            && let Some(update) = quest_service::view(sim, character_id)
        {
            sim.send(conn, ack, &update);
            quest_stamp_update = Some(stamp);
        }
        if let Some(session) = sim.sessions.get_mut(&key) {
            session.initial = initial;
            session.combat_hash = combat_hash;
            session.resource_hash = resource_hash;
            session.bag_rev = bag_rev;
            session.nearby = nearby;
            if let Some(packet) = npc_packet {
                session.npc_packet = packet;
            }
            session.quest_stamp = quest_stamp_update.unwrap_or(quest_stamp);
        }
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

fn resource_signature(resources: &[GatheringState]) -> u64 {
    let mut hasher = DefaultHasher::new();
    resources.len().hash(&mut hasher);
    for resource in resources {
        resource.id.hash(&mut hasher);
        resource.kind.hash(&mut hasher);
        resource.site.hash(&mut hasher);
        resource.hp.hash(&mut hasher);
        resource.worker.hash(&mut hasher);
        resource.start.hash(&mut hasher);
        resource.contact.hash(&mut hasher);
        resource.coords.hash(&mut hasher);
    }
    hasher.finish()
}

/// Live arena monsters for one private run. The world population does not own
/// these actors, so the snapshot has to collect them from combat state.
pub(crate) fn arena_monster_entries(sim: &Sim, match_id: i64) -> Vec<MonsterEntry> {
    let mut entries = Vec::new();
    for (id, actor) in &sim.combat.actors {
        if actor.arena_match != Some(match_id)
            || actor.region.as_deref() != Some("arena")
            || !actor.is_monster()
            || actor.dead
            || actor.hp <= 0
        {
            continue;
        }
        let Some(species) = actor.species() else {
            continue;
        };
        let Some(point) = actor.point else {
            continue;
        };
        entries.push(MonsterEntry {
            id: *id,
            target: actor.target.unwrap_or(0),
            point,
            species: species.to_string(),
        });
    }
    entries
}

fn closest(entries: &[MonsterEntry], around: Option<Point>) -> Vec<MonsterEntry> {
    let mut near: Vec<&MonsterEntry> = entries.iter().collect();
    if let Some(around) = around {
        let gap = |entry: &&MonsterEntry| {
            around
                .horizontal()
                .distance_squared(entry.point.horizontal())
        };
        near.select_nth_unstable_by_key(MONSTERS_SENT - 1, gap);
    }
    near.into_iter().take(MONSTERS_SENT).cloned().collect()
}

fn monster_entries(sim: &Sim, region: &str) -> Vec<MonsterEntry> {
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
    if let Some(match_id) = region
        .strip_prefix("arena-")
        .and_then(|value| value.parse::<i64>().ok())
    {
        entries.extend(arena_monster_entries(sim, match_id));
    }
    entries
}

fn monster_snapshot(
    entries: Vec<MonsterEntry>,
    region: &str,
    tick: u64,
) -> Option<crate::protocol::EncodedPayload> {
    let message = MonsterSnapshot { tick, entries };
    match message.encoded_payload() {
        Ok(payload) => Some(payload),
        Err(error) => {
            eprintln!("[session] encoding monster snapshot for {region}: {error}");
            None
        }
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
    use crate::game::models::nav::NavigationMap;

    #[test]
    fn clients_only_hear_of_npcs_they_can_draw() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        for (city, contact, resident) in [("town", 1500, 1400), ("desert", 1501, 1300)] {
            let map = NavigationMap::load(&root.join(format!("maps/{city}.nav"))).unwrap();
            let dir = tempfile::tempdir().unwrap();
            let layout =
                NpcLayout::new(&map, dir.path(), &root.join("../data"), &root.join("data"))
                    .unwrap();
            let sees = |build, id| actors_for(&layout, build).iter().any(|npc| npc.id == id);
            for (build, scenery, contacts) in
                [(18, false, false), (19, true, false), (20, true, true)]
            {
                assert!(sees(build, 103));
                assert_eq!(sees(build, resident), scenery);
                assert_eq!(sees(build, contact), contacts);
            }
        }
    }
}
