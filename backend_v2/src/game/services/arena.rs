//! Ranked arena offers and matches.
//!
//! Java keeps a `Battle` per match and a `Session` region keyed by
//! `arena-<id>`. Rust keeps the combat actor in the shared `"arena"` map
//! region and uses `actor.arena_match` plus the session region for isolation.

use crate::events::{Event, MovementEvent, SurvivalEvent};
use crate::game::combat::core::cleanup;
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::hero as bridge;
use crate::game::models::session::Session;
use crate::game::services::combat as combat_service;
use crate::game::services::survival;
use crate::ids::ConnId;
use crate::protocol::messages::arena_update::{ArenaMatchView, ArenaPlayer, ArenaUpdate};
use crate::sim::state::Sim;
use indexmap::IndexMap;

const SERVICE: i32 = 118;
const INVITE: u64 = 3_000;
const COUNTDOWN: u64 = 300;
const LIMIT: u64 = 30_000;
const EXIT_DELAY: u64 = 125;

#[derive(Debug, Clone)]
pub(crate) struct Offer {
    pub id: i64,
    pub from: i64,
    pub to: i64,
    pub until: u64,
}

#[derive(Debug, Clone)]
pub(crate) struct ArenaMatch {
    pub id: i64,
    pub a: i64,
    pub b: i64,
    pub start: u64,
    pub key: String,
    pub title: String,
    pub viewers: Vec<i64>,
    pub exit: u64,
    pub result: String,
    pub a_name: String,
    pub b_name: String,
}

#[derive(Debug, Default)]
pub struct Arena {
    pub(crate) offers: Vec<Offer>,
    pub(crate) matches: IndexMap<i64, ArenaMatch>,
    pub(crate) serial: i64,
}

/// Java `Arena.request`.
pub(crate) fn request(sim: &mut Sim, conn: ConnId, op: u8, argument: i64) -> Vec<Event> {
    let Some(session) = sim.sessions.get(&conn).cloned() else {
        return Vec::new();
    };
    let id = session.character_id;
    let now = sim.tick;
    if let Some(run_id) = session.survival_id {
        if op == 7 && argument == run_id {
            return vec![Event::Survival(SurvivalEvent::Acknowledge { run: run_id })];
        }
        return Vec::new();
    }
    if session.match_id.is_some() {
        if op == 5 && session.viewing {
            if let Some((index, key, mut detached)) = take_session(sim, id) {
                restore_session(sim, &mut detached, "Left spectator view.");
                sim.sessions.shift_insert(index, key, detached);
            }
        }
        return Vec::new();
    }
    if op == 2 || op == 3 {
        let Some(index) = sim
            .arena
            .offers
            .iter()
            .position(|offer| offer.id == argument && offer.to == id)
        else {
            return Vec::new();
        };
        let offer = sim.arena.offers.remove(index);
        if op == 3 {
            let name = hero_name(sim, id);
            tell_id(sim, offer.from, &format!("{name} declined."));
            return Vec::new();
        }
        let inviter_desk = at_desk(sim, offer.from);
        let invitee_available = available(sim, id);
        let same_region = session_region(sim, offer.from)
            .zip(session_region(sim, id))
            .is_some_and(|(left, right)| left == right);
        if now >= offer.until || !inviter_desk || !invitee_available || !same_region {
            tell_id(sim, id, "Invitation expired.");
            tell_id(sim, offer.from, "Invitation expired.");
            return Vec::new();
        }
        if let Err(error) = sim.world.ensure_arena() {
            eprintln!("[arena] loading arena map: {error:#}");
            return Vec::new();
        }
        let a_name = hero_name(sim, offer.from);
        let b_name = hero_name(sim, id);
        let match_id = offer.id;
        let title = format!("{a_name} vs {b_name}");
        sim.arena.matches.insert(
            match_id,
            ArenaMatch {
                id: match_id,
                a: offer.from,
                b: id,
                start: now + COUNTDOWN,
                key: format!("arena-{match_id}"),
                title,
                viewers: Vec::new(),
                exit: 0,
                result: String::new(),
                a_name,
                b_name,
            },
        );
        let mut events = enter_session(sim, offer.from, -1, match_id);
        events.extend(enter_session(sim, id, 1, match_id));
        return events;
    }
    if op == 7 {
        return Vec::new();
    }
    if !at_desk(sim, id) {
        tell_id(sim, id, "Talk to Varric nearby.");
        return Vec::new();
    }
    match op {
        0 => list(sim, &session),
        1 => invite(sim, &session, argument),
        4 => watch(sim, &session, argument),
        6 => vec![Event::Survival(SurvivalEvent::Start { player: id })],
        _ => Vec::new(),
    }
}

fn invite(sim: &mut Sim, session: &Session, target: i64) -> Vec<Event> {
    let id = session.character_id;
    let peer_available = available(sim, target);
    let same_region = session_region(sim, target).is_some_and(|region| region == session.region);
    let peer_account = sim
        .session_for_character(target)
        .map(|peer| peer.account_id);
    if !peer_available
        || !same_region
        || busy(sim, id)
        || busy(sim, target)
        || peer_account == Some(session.account_id)
    {
        tell(sim, session, "Challenger unavailable.");
        return Vec::new();
    }
    sim.arena.serial = sim.arena.serial.saturating_add(1);
    let serial = sim.arena.serial;
    let until = sim.tick + INVITE;
    sim.arena.offers.push(Offer {
        id: serial,
        from: id,
        to: target,
        until,
    });
    let name = format!("{} @{}", hero_name(sim, id), session.username);
    let message = ArenaUpdate::Invite {
        id: serial,
        name,
        until,
    };
    send_to_id(sim, target, &message);
    tell(
        sim,
        session,
        "Challenge sent. Stay near Varric for 30 seconds.",
    );
    Vec::new()
}

fn watch(sim: &mut Sim, session: &Session, match_id: i64) -> Vec<Event> {
    let id = session.character_id;
    let unavailable = sim
        .arena
        .matches
        .get(&match_id)
        .is_none_or(|arena| arena.exit != 0)
        || busy(sim, id);
    if unavailable {
        tell(sim, session, "Match unavailable.");
        return Vec::new();
    }
    if let Err(error) = sim.world.ensure_arena() {
        eprintln!("[arena] loading arena map: {error:#}");
        tell(sim, session, "Match unavailable.");
        return Vec::new();
    }
    enter_session(sim, id, 0, match_id)
}

fn list(sim: &mut Sim, session: &Session) -> Vec<Event> {
    let id = session.character_id;
    let mut players = Vec::new();
    let peers: Vec<(i64, i64, String)> = sim
        .sessions
        .values()
        .map(|peer| (peer.character_id, peer.account_id, peer.region.clone()))
        .collect();
    for (peer_id, account, region) in peers {
        if available(sim, peer_id)
            && peer_id != id
            && region == session.region
            && !busy(sim, peer_id)
            && account != session.account_id
        {
            let name = hero_name(sim, peer_id);
            let username = sim
                .session_for_character(peer_id)
                .map(|peer| peer.username.clone())
                .unwrap_or_default();
            players.push(ArenaPlayer {
                id: peer_id,
                name: format!("{name}  @{username}"),
            });
        }
    }
    let ranking = match sim.store.arena_ranking() {
        Ok(ranking) => ranking,
        Err(error) => {
            eprintln!("[arena] rankings: {error:#}");
            tell(sim, session, "Rankings unavailable.");
            return Vec::new();
        }
    };
    let matches: Vec<ArenaMatchView> = sim
        .arena
        .matches
        .values()
        .filter(|arena| arena.exit == 0)
        .map(|arena| ArenaMatchView {
            id: arena.id,
            title: arena.title.clone(),
        })
        .collect();
    let message = ArenaUpdate::List {
        players,
        matches,
        ranking,
    };
    send(sim, session, &message);
    Vec::new()
}

pub(crate) fn busy(sim: &Sim, id: i64) -> bool {
    sim.arena
        .offers
        .iter()
        .any(|offer| offer.from == id || offer.to == id)
}

pub(crate) fn available(sim: &Sim, id: i64) -> bool {
    let Some(session) = sim.session_for_character(id) else {
        return false;
    };
    if session.expires != 0 || session.transferring || session.in_arena() {
        return false;
    }
    if let Some(actor) = sim.combat.actor(id) {
        if actor.hp <= 0 || actor.opponent.is_some() {
            return false;
        }
    } else if let Some(hero) = sim.heroes.get(&id) {
        if hero.unit.hp <= 0 || hero.opponent != 0 {
            return false;
        }
    } else {
        return false;
    }
    !combat_service::active_combat(sim, id)
}

pub(crate) fn at_desk(sim: &Sim, id: i64) -> bool {
    available(sim, id) && sim.world.near_service(id, SERVICE)
}

fn session_region(sim: &Sim, id: i64) -> Option<String> {
    sim.session_for_character(id)
        .map(|session| session.region.clone())
}

fn hero_name(sim: &Sim, id: i64) -> String {
    sim.heroes
        .get(&id)
        .map(|hero| hero.name.clone())
        .or_else(|| {
            sim.session_for_character(id)
                .map(|session| session.character_name.clone())
        })
        .or_else(|| sim.combat.actor(id).map(|actor| actor.name.clone()))
        .unwrap_or_default()
}

/// Java `Arena.before`: expire offers whose inviter left the desk or whose
/// invitee became busy.
pub(crate) fn before(sim: &mut Sim, now: u64) {
    let offers = std::mem::take(&mut sim.arena.offers);
    let mut keep = Vec::with_capacity(offers.len());
    for offer in offers {
        if now < offer.until && at_desk(sim, offer.from) && available(sim, offer.to) {
            keep.push(offer);
            continue;
        }
        tell_id(sim, offer.from, "Challenge expired.");
        let message = ArenaUpdate::Expired { id: offer.id };
        send_to_id(sim, offer.to, &message);
    }
    sim.arena.offers = keep;
}

/// Java `Arena.after`: settle deaths and timeouts, then finish matches whose
/// exit window elapsed.
pub(crate) fn after(sim: &mut Sim, now: u64) -> Vec<Event> {
    let ids: Vec<i64> = sim.arena.matches.keys().copied().collect();
    let mut events = Vec::new();
    for match_id in ids {
        let Some(arena) = sim.arena.matches.get(&match_id).cloned() else {
            continue;
        };
        if arena.exit != 0 {
            if now >= arena.exit {
                finish_match(sim, match_id, None);
            }
            continue;
        }
        let a_dead = participant_dead(sim, arena.a);
        let b_dead = participant_dead(sim, arena.b);
        if a_dead || b_dead || now >= arena.start + LIMIT {
            events.extend(settle_match(sim, &arena, now));
            let score = if a_dead == b_dead {
                0
            } else if a_dead {
                -1
            } else {
                1
            };
            resolve_match(sim, match_id, score);
            if let Some(arena) = sim.arena.matches.get_mut(&match_id) {
                arena.exit = now + EXIT_DELAY;
            }
        }
    }
    events
}

/// Java `Arena.retire`: expire this session's offers, then restore or settle
/// its match. The session may already be detached from `sim.sessions`.
pub(crate) fn retire(sim: &mut Sim, session: &mut Session) {
    let id = session.character_id;
    let offers = std::mem::take(&mut sim.arena.offers);
    let mut keep = Vec::with_capacity(offers.len());
    for offer in offers {
        if offer.from != id && offer.to != id {
            keep.push(offer);
            continue;
        }
        if offer.from == id {
            let message = ArenaUpdate::Expired { id: offer.id };
            send_to_id(sim, offer.to, &message);
        } else {
            tell_id(sim, offer.from, "Opponent left.");
        }
    }
    sim.arena.offers = keep;
    let Some(match_id) = session.match_id else {
        return;
    };
    if session.viewing {
        restore_session(sim, session, "");
        return;
    }
    let Some(arena) = sim.arena.matches.get(&match_id).cloned() else {
        restore_session(sim, session, "");
        return;
    };
    if arena.exit == 0 {
        let score = if id == arena.a { -1 } else { 1 };
        resolve_match(sim, match_id, score);
    }
    finish_match(sim, match_id, Some(session));
}

fn participant_dead(sim: &Sim, id: i64) -> bool {
    sim.combat.actor(id).map_or_else(
        || sim.heroes.get(&id).is_none_or(|hero| hero.unit.hp <= 0),
        |actor| actor.hp <= 0,
    )
}

fn settle_match(sim: &mut Sim, arena: &ArenaMatch, now: u64) -> Vec<Event> {
    let mut events = Vec::new();
    for id in [arena.a, arena.b] {
        let cancel_events = cleanup::cancel(sim, id);
        events.extend(stop_events_now(sim, cancel_events));
        sim.world.stop(id, now as i64);
        if let Some(actor) = sim.combat.actor_mut(id) {
            actor.frozen = true;
        }
    }
    events
}

pub(crate) fn stop_events_now(sim: &mut Sim, events: Vec<Event>) -> Vec<Event> {
    let mut remaining = Vec::new();
    for event in events {
        match event {
            Event::Movement(MovementEvent::StopRequested { id, tick }) => {
                sim.world.stop(id, tick);
            }
            other => remaining.push(other),
        }
    }
    remaining
}

fn resolve_match(sim: &mut Sim, match_id: i64, score: i32) {
    let Some(arena) = sim.arena.matches.get(&match_id) else {
        return;
    };
    let a = arena.a;
    let b = arena.b;
    let a_name = arena.a_name.clone();
    let b_name = arena.b_name.clone();
    let mut result = if score == 0 {
        "Draw".to_string()
    } else if score > 0 {
        format!("{a_name} wins")
    } else {
        format!("{b_name} wins")
    };
    if let Err(error) = sim.store.rate_arena(a, b, i64::from(score)) {
        eprintln!("[arena] rating: {error:#}");
        result.push_str(" \u{00B7} rating unavailable");
    }
    if let Some(arena) = sim.arena.matches.get_mut(&match_id) {
        arena.result = result;
    }
}

/// Finish a match: remove it, restore viewers first, then both participants.
/// `detached` is the retiring session when it is no longer in `sim.sessions`.
fn finish_match(sim: &mut Sim, match_id: i64, mut detached: Option<&mut Session>) {
    let Some(arena) = sim.arena.matches.shift_remove(&match_id) else {
        if let Some(session) = detached {
            restore_session(sim, session, "");
        }
        return;
    };
    let result = arena.result.clone();
    for viewer in arena.viewers {
        if let Some((index, key, mut session)) = take_session(sim, viewer) {
            restore_session(sim, &mut session, &result);
            sim.sessions.shift_insert(index, key, session);
        }
    }
    for id in [arena.a, arena.b] {
        if let Some(session) = detached.as_deref_mut()
            && session.character_id == id
        {
            restore_session(sim, session, &result);
        } else if let Some((index, key, mut session)) = take_session(sim, id) {
            restore_session(sim, &mut session, &result);
            sim.sessions.shift_insert(index, key, session);
        }
    }
}

fn enter_session(sim: &mut Sim, id: i64, side: i32, match_id: i64) -> Vec<Event> {
    let Some((index, key, mut session)) = take_session(sim, id) else {
        return Vec::new();
    };
    let events = enter_taken(sim, &mut session, side, match_id);
    sim.sessions.shift_insert(index, key, session);
    events
}

fn enter_taken(sim: &mut Sim, session: &mut Session, side: i32, match_id: i64) -> Vec<Event> {
    let Some(key) = sim
        .arena
        .matches
        .get(&match_id)
        .map(|arena| arena.key.clone())
    else {
        return Vec::new();
    };
    let id = session.character_id;
    let viewing = side == 0;
    let events = enter_arena(sim, session, side, key, match_id, viewing);
    if session.arena_original.is_none() {
        return events;
    }
    session.match_id = Some(match_id);
    session.viewing = viewing;
    if viewing && let Some(arena) = sim.arena.matches.get_mut(&match_id) {
        arena.viewers.push(id);
    }
    sync_session(sim, session);
    events
}

/// Move one character from the world into the shared arena court.
///
/// The caller decides whether the entry is ranked (`match_id`) or survival
/// (`survival_id`). The actor scope is always unique across both systems.
pub(crate) fn enter_arena(
    sim: &mut Sim,
    session: &mut Session,
    side: i32,
    key: String,
    scope_id: i64,
    viewing: bool,
) -> Vec<Event> {
    let id = session.character_id;
    if let Err(error) = sim.world.ensure_arena() {
        eprintln!("[arena] loading arena map: {error:#}");
        return Vec::new();
    }
    let home = sim.world.location(id);
    let home_region = session.region.clone();
    let cleanup_events = cleanup::leave_battle(sim, id);
    let mut events = stop_events_now(sim, cleanup_events);
    sync_original(sim, id);
    let Some(original) = sim.combat.actor(id).cloned() else {
        return events;
    };
    if let Err(error) = sim.world.enter_court(id, side) {
        eprintln!("[arena] entering court: {error:#}");
        return events;
    }
    sim.combat.remove_actor(id);
    session.home = home;
    session.home_region = Some(home_region);
    session.arena_original = Some(Box::new(original));
    session.region = key;
    session.initial = true;
    let point = sim.world.snapshot(id).map(|snapshot| snapshot.position);
    let name = sim
        .heroes
        .get(&id)
        .map(|hero| hero.name.clone())
        .unwrap_or_else(|| session.character_name.clone());
    let mut actor = Combatant::new_hero(id, name, point);
    if let Some(hero) = sim.heroes.get(&id) {
        actor.stats = bridge::base_sheet(hero, &sim.catalogs.items);
        actor.original_max_hp = actor.max_hp();
        actor.hp = actor.max_hp();
        actor.abilities = bridge::abilities(hero, &sim.catalogs.items);
        actor.item_uids = bridge::item_uids(hero);
    }
    actor.region = Some("arena".to_string());
    actor.arena_match = Some(scope_id);
    actor.spectating = viewing;
    actor.frozen = viewing;
    sim.combat.insert_actor(actor);
    events.extend(combat_service::sync_carriers(sim, id));
    if let Some(actor) = sim.combat.actor_mut(id) {
        actor.hp = actor.max_hp();
    }
    events
}

fn sync_original(sim: &mut Sim, id: i64) {
    let Some(actor) = sim.combat.actor(id).cloned() else {
        return;
    };
    if let Some(hero) = sim.heroes.get_mut(&id) {
        bridge::sync_to_hero(hero, &actor, &sim.combat, &sim.catalogs.items, sim.tick);
    }
}

pub(crate) fn restore_session(sim: &mut Sim, session: &mut Session, text: &str) {
    let id = session.character_id;
    if let Some(match_id) = session.match_id
        && let Some(arena) = sim.arena.matches.get_mut(&match_id)
    {
        arena.viewers.retain(|viewer| *viewer != id);
    }
    let region = session
        .home_region
        .clone()
        .unwrap_or_else(|| session.region.clone());
    let home = session.home;
    sim.world.despawn(id);
    let _ = sim.world.restore(id, &region, home);
    if let Some(original) = session.arena_original.take() {
        let mut actor = *original;
        actor.region = Some(region.clone());
        actor.arena_match = None;
        actor.spectating = false;
        actor.frozen = false;
        if let Some(point) = sim.world.snapshot(id).map(|snapshot| snapshot.position) {
            actor.point = Some(point);
        }
        sim.combat.insert_actor(actor);
    } else if let Some(actor) = sim.combat.actor_mut(id) {
        actor.region = Some(region.clone());
        actor.arena_match = None;
        actor.spectating = false;
        actor.frozen = false;
    }
    session.region = region;
    session.match_id = None;
    session.survival_id = None;
    session.viewing = false;
    session.home = None;
    session.home_region = None;
    session.initial = true;
    let message = ArenaUpdate::Return {
        text: text.to_string(),
    };
    send(sim, session, &message);
}

/// Return one character to the world after its session was detached.
pub(crate) fn return_character(sim: &mut Sim, id: i64, text: &str) {
    if let Some((index, key, mut session)) = take_session(sim, id) {
        restore_session(sim, &mut session, text);
        sim.sessions.shift_insert(index, key, session);
    }
}

/// Java `Arena.sync`, called after a resume attaches to the session.
pub(crate) fn sync_conn(sim: &Sim, conn: ConnId) {
    if let Some(session) = sim.sessions.get(&conn) {
        if session.survival_id.is_some() {
            survival::sync_session(sim, session);
        } else {
            sync_session(sim, session);
        }
    }
}

fn sync_session(sim: &Sim, session: &Session) {
    let Some(match_id) = session.match_id else {
        let message = ArenaUpdate::Return {
            text: String::new(),
        };
        send(sim, session, &message);
        return;
    };
    let Some(arena) = sim.arena.matches.get(&match_id) else {
        return;
    };
    let message = ArenaUpdate::Enter {
        title: arena.title.clone(),
        start: arena.start,
        end: arena.start + LIMIT,
        watch: session.viewing,
        a: arena.a,
        b: arena.b,
    };
    send(sim, session, &message);
}

pub(crate) fn take_session(sim: &mut Sim, id: i64) -> Option<(usize, ConnId, Session)> {
    let conn = sim.session_for_character(id)?.conn;
    let index = sim.sessions.get_index_of(&conn)?;
    let session = sim.sessions.shift_remove(&conn)?;
    Some((index, conn, session))
}

pub(crate) fn send(sim: &Sim, session: &Session, message: &ArenaUpdate) {
    if session.expires != 0 {
        return;
    }
    sim.send(session.conn, session.ack, message);
}

pub(crate) fn tell(sim: &Sim, session: &Session, text: &str) {
    let message = ArenaUpdate::Notice {
        text: text.to_string(),
    };
    send(sim, session, &message);
}

pub(crate) fn send_to_id(sim: &Sim, id: i64, message: &ArenaUpdate) {
    if let Some(session) = sim.session_for_character(id) {
        send(sim, session, message);
    }
}

pub(crate) fn tell_id(sim: &Sim, id: i64, text: &str) {
    if let Some(session) = sim.session_for_character(id) {
        tell(sim, session, text);
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;
    use std::path::Path;
    use std::sync::Arc;

    use rusqlite::params;
    use serde_json::Value;
    use tokio::sync::mpsc::UnboundedReceiver;

    use super::*;
    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::events::engine::Engine;
    use crate::events::handlers::dispatch;
    use crate::events::metrics::Metrics;
    use crate::events::session::SessionEvent;
    use crate::events::{ArenaEvent, CombatEvent, SurvivalEvent, TickEvent};
    use crate::game::combat::state::action::{DamageOrigin, DamageSpec};
    use crate::game::combat::state::actor::Combatant;
    use crate::game::models::inventory::{Bag, Inventory};
    use crate::game::models::nav::Point;
    use crate::game::models::position::WorldPosition;
    use crate::game::services::survival::Status;
    use crate::game::services::world::{World, WorldResult};
    use crate::protocol::from_client_packet;
    use crate::protocol::net::{ConnectionRegistry, Outbound};
    use crate::protocol::requests;
    use crate::protocol::{MessageType, Packet};
    use crate::sim::state::{Sim, SimServices};
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    const A: ConnId = ConnId(7);
    const B: ConnId = ConnId(8);
    const C: ConnId = ConnId(9);
    const HERO: i64 = 1;
    const RIVAL: i64 = 2;
    const OBSERVER: i64 = 3;

    struct Fixture {
        sim: Sim,
        packets: HashMap<ConnId, UnboundedReceiver<Outbound>>,
        _directory: tempfile::TempDir,
    }

    fn wire(packet: &Packet) -> Value {
        Fixture::wire(packet)
    }

    impl Fixture {
        fn packet(&mut self, conn: ConnId, sequence: u16, kind: MessageType, payload: Vec<u8>) {
            let packet = Packet::new(sequence, kind, payload).unwrap();
            self.run(from_client_packet(conn, packet));
        }

        fn request(&mut self, conn: ConnId, sequence: u16, op: u8, id: i64) {
            let mut payload = vec![op];
            payload.extend_from_slice(&(id as i32).to_be_bytes());
            self.packet(conn, sequence, MessageType::ArenaRequest, payload);
        }

        fn run(&mut self, event: Event) {
            let mut engine = Engine::new(Arc::new(Metrics::disabled()));
            engine.enqueue(event);
            let now = self.sim.tick;
            engine.drain(now, &mut |event| dispatch(&mut self.sim, event));
        }

        fn next_packet(&mut self, conn: ConnId) -> Packet {
            let out = self
                .packets
                .get_mut(&conn)
                .unwrap()
                .try_recv()
                .expect("expected a response packet");
            out.into_packet()
        }

        fn next_kind(&mut self, conn: ConnId, kind: MessageType) -> Packet {
            loop {
                let packet = self.next_packet(conn);
                if packet.message_type == kind {
                    return packet;
                }
            }
        }

        fn wire(packet: &Packet) -> Value {
            match packet.message_type {
                MessageType::ArenaUpdate => {
                    crate::protocol::messages::test_decode::arena_update(&packet.payload)
                }
                MessageType::InventoryUpdate => {
                    crate::protocol::messages::test_decode::inventory_update(&packet.payload)
                }
                MessageType::ChatMessage => {
                    crate::protocol::messages::test_decode::chat_message(&packet.payload)
                }
                MessageType::GroundUpdate => {
                    crate::protocol::messages::test_decode::ground_update(&packet.payload)
                }
                kind => panic!("unexpected message {kind:?}"),
            }
            .unwrap()
        }

        fn next_arena(&mut self, conn: ConnId) -> Value {
            let packet = self.next_kind(conn, MessageType::ArenaUpdate);
            crate::protocol::messages::test_decode::arena_update(&packet.payload).unwrap()
        }

        fn start_match(&mut self) -> i64 {
            self.request(A, 1, 0, 0);
            let list = self.next_arena(A);
            assert_eq!(list["type"], "list");
            let rival = list["players"]
                .as_array()
                .unwrap()
                .iter()
                .find(|player| player["id"] == RIVAL)
                .expect("rival in list");
            assert_eq!(rival["name"], "Rival  @rival");

            self.request(A, 2, 1, RIVAL);
            let notice = self.next_arena(A);
            assert_eq!(notice["type"], "notice");
            assert_eq!(
                notice["text"],
                "Challenge sent. Stay near Varric for 30 seconds."
            );
            let invite = self.next_arena(B);
            assert_eq!(invite["type"], "invite");
            assert_eq!(invite["name"], "Hero @tester");
            let offer = invite["id"].as_i64().unwrap();

            self.request(B, 3, 2, offer);
            let b_enter = self.next_arena(B);
            let a_enter = self.next_arena(A);
            assert_eq!(a_enter["type"], "enter");
            assert_eq!(b_enter["type"], "enter");
            assert_eq!(a_enter["watch"], false);
            assert_eq!(b_enter["a"], HERO);
            assert_eq!(b_enter["b"], RIVAL);
            offer
        }
    }

    fn fixture() -> Fixture {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("arena.sqlite");
        let config = Arc::new(
            Config::from_args([
                "--root".to_string(),
                root.display().to_string(),
                "--db".to_string(),
                db.display().to_string(),
            ])
            .unwrap(),
        );
        let mut world = World::load_regions(&root.join("backend_v2/maps"), &["town"]).unwrap();
        world
            .enable_npcs_with_defaults(
                "town",
                &root.join("backend_v2/tests/world-edits"),
                &root.join("data"),
                &root.join("backend_v2/data"),
            )
            .unwrap();
        let store = Arc::new(Store::open(config.db_path.clone()).unwrap());
        {
            let connection = store.connect().unwrap();
            for (id, account, username, name) in [
                (1, 1, "tester", "Hero"),
                (2, 2, "rival", "Rival"),
                (3, 3, "observer", "Observer"),
            ] {
                connection
                    .execute(
                        "INSERT INTO accounts(id,username,password) VALUES(?1,?2,'')",
                        params![account, username],
                    )
                    .unwrap();
                connection
                    .execute(
                        "INSERT INTO characters(id,account_id,name,region,look) VALUES(?1,?2,?3,'town',0)",
                        params![id, account, name],
                    )
                    .unwrap();
            }
        }
        let market = Arc::new(
            BlackMarket::load(store.clone(), &root.join("data/black_market.json")).unwrap(),
        );
        let catalogs = Arc::new(Catalogs {
            combat: Arc::new(CombatCatalog::load(root.join("data")).unwrap()),
            items: Arc::new(
                ItemCatalog::load(
                    root.join("backend_v2/data/inventory.json"),
                    root.join("data/crafting.json"),
                    root.join("data/equipment.json"),
                )
                .unwrap(),
            ),
            monsters: Arc::new(
                MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap(),
            ),
            quests: Arc::new(
                QuestCatalog::load(
                    root.join("data/quests.json"),
                    root.join("assets/audio"),
                    root.join("voice_source"),
                )
                .unwrap(),
            ),
        });
        let registry = Arc::new(ConnectionRegistry::new());
        let mut packets = HashMap::new();
        for conn in [A, B, C] {
            let (out, receiver) = tokio::sync::mpsc::unbounded_channel();
            registry.register(conn, out);
            packets.insert(conn, receiver);
        }
        let mut sim = Sim::new(
            config,
            registry,
            Arc::new(LiveStatus::new()),
            world,
            catalogs,
            {
                let (events, input) = crate::sim::run::channel();
                std::mem::forget(input);
                events
            },
            SimServices { store, market },
        );
        sim.now_ms = 1_000_000;
        for (conn, id, username, name) in [
            (A, HERO, "tester", "Hero"),
            (B, RIVAL, "rival", "Rival"),
            (C, OBSERVER, "observer", "Observer"),
        ] {
            assert_eq!(sim.world.spawn(id, "town"), WorldResult::Spawned);
            sim.sessions.insert(
                conn,
                crate::game::models::session::Session::new(
                    conn,
                    id,
                    username.to_string(),
                    id,
                    name.to_string(),
                    "town".to_string(),
                    0,
                ),
            );
            let mut actor = Combatant::new_hero(id, name.to_string(), Some(Point::new(0, 0, 0)));
            actor.region = Some("town".to_string());
            sim.combat.insert_actor(actor);
            sim.inventories
                .insert(id, Inventory::new(id, Bag::default()));
        }
        stand_at_arena(&mut sim);
        Fixture {
            sim,
            packets,
            _directory: directory,
        }
    }

    fn stand_at_arena(sim: &mut Sim) {
        let target = sim
            .world
            .npcs("town")
            .and_then(|layout| layout.service(118))
            .expect("town arena service");
        let map = sim.world.map("town").unwrap();
        let cell = map.nearest(target, 2100, 750);
        assert!(cell >= 0);
        let point = map.point(cell);
        for id in [HERO, RIVAL, OBSERVER] {
            assert_eq!(
                sim.world
                    .move_to(id, WorldPosition::new(point.x, point.y), sim.tick as i64),
                WorldResult::Accepted
            );
            for tick in 1..60_000 {
                if !sim.world.snapshot(id).unwrap().moving {
                    break;
                }
                sim.world.advance(id, tick);
            }
            assert!(!sim.world.snapshot(id).unwrap().moving);
            assert!(sim.world.near_service(id, 118));
        }
    }

    #[test]
    fn lists_invites_accepts_and_enters_both_sides() {
        let mut fixture = fixture();
        let match_id = fixture.start_match();
        let region = format!("arena-{match_id}");

        for conn in [A, B] {
            let session = &fixture.sim.sessions[&conn];
            assert_eq!(session.match_id, Some(match_id));
            assert!(!session.viewing);
            assert_eq!(session.region, region);
            let actor = fixture.sim.combat.actor(session.character_id).unwrap();
            assert_eq!(actor.region.as_deref(), Some("arena"));
            assert_eq!(actor.arena_match, Some(match_id));
            assert!(!actor.spectating);
            assert!(!actor.frozen);
        }
        let arena = &fixture.sim.arena.matches[&match_id];
        assert_eq!(arena.title, "Hero vs Rival");
        assert_eq!(arena.key, region);
        assert_eq!(arena.start, 300);
        assert_eq!(arena.exit, 0);
    }

    #[test]
    fn match_gate_locks_inventory_and_drops_duels() {
        let mut fixture = fixture();
        fixture.start_match();
        fixture.sim.tick = 300;
        fixture.packet(A, 11, MessageType::InventoryRequest, Vec::new());
        let packet = fixture.next_kind(A, MessageType::InventoryUpdate);
        let body: Value = wire(&packet);
        assert_eq!(body["message"], "Equipment locked during match.");
        assert_eq!(fixture.sim.sessions[&A].ack, 11);

        let mut duel = Vec::new();
        duel.extend_from_slice(&(RIVAL as i32).to_be_bytes());
        while fixture.packets.get_mut(&A).unwrap().try_recv().is_ok() {}
        fixture.packet(A, 12, MessageType::DuelRequest, duel);
        assert_eq!(fixture.sim.sessions[&A].ack, 12);
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());

        fixture.packet(A, 13, MessageType::ChatRequest, requests::encode::chat(""));
        let packet = fixture.next_kind(A, MessageType::ChatMessage);
        let body: Value = wire(&packet);
        assert_eq!(body["channel"], "system");
        assert_eq!(body["text"], "Unknown or muted channel.");
        assert_eq!(fixture.sim.sessions[&A].ack, 13);
    }

    #[test]
    fn spectators_see_the_match_and_can_return() {
        let mut fixture = fixture();
        let match_id = fixture.start_match();
        fixture.sim.tick = 300;
        assert_eq!(
            fixture.sim.sessions.keys().copied().collect::<Vec<_>>(),
            vec![A, B, C]
        );
        fixture.request(C, 4, 4, match_id);
        let enter = fixture.next_arena(C);
        assert_eq!(enter["type"], "enter");
        assert_eq!(enter["watch"], true);
        assert_eq!(
            fixture.sim.sessions.keys().copied().collect::<Vec<_>>(),
            vec![A, B, C]
        );
        assert_eq!(fixture.sim.arena.matches[&match_id].viewers, vec![OBSERVER]);
        let observer = &fixture.sim.sessions[&C];
        assert!(observer.viewing);
        let actor = fixture.sim.combat.actor(OBSERVER).unwrap();
        assert!(actor.spectating);
        assert!(actor.frozen);

        let frame = crate::game::combat::frame::build(
            &mut fixture.sim,
            "arena-1",
            OBSERVER,
            Arc::new(Vec::new()),
        );
        assert_eq!(frame.heroes.len(), 3);
        assert_eq!(frame.heroes[&OBSERVER].name.as_deref(), Some("Observer"));
        assert_eq!(frame.heroes[&HERO].hostile, Some(false));
        assert_eq!(frame.heroes[&RIVAL].hostile, Some(false));

        fixture.request(C, 5, 5, 0);
        let returned = fixture.next_arena(C);
        assert_eq!(returned["type"], "return");
        assert_eq!(returned["text"], "Left spectator view.");
        assert_eq!(fixture.sim.sessions[&C].match_id, None);
        assert!(
            !fixture.sim.arena.matches[&match_id]
                .viewers
                .contains(&OBSERVER)
        );
        let actor = fixture.sim.combat.actor(OBSERVER).unwrap();
        assert_eq!(actor.region.as_deref(), Some("town"));
        assert_eq!(actor.arena_match, None);
        assert!(!actor.spectating);
        assert!(!actor.frozen);
        assert_eq!(
            fixture.sim.sessions.keys().copied().collect::<Vec<_>>(),
            vec![A, B, C]
        );
    }

    #[test]
    fn settlement_freezes_the_final_pose_and_restores_both_sides() {
        let mut fixture = fixture();
        let home_hero = fixture.sim.world.snapshot(HERO).unwrap().position;
        let home_rival = fixture.sim.world.snapshot(RIVAL).unwrap().position;
        let match_id = fixture.start_match();
        fixture.sim.tick = 300;
        fixture.sim.combat.actor_mut(HERO).unwrap().hp = 0;

        fixture.run(Event::Arena(ArenaEvent::After { tick: 301 }));
        let arena = &fixture.sim.arena.matches[&match_id];
        assert_eq!(arena.result, "Rival wins");
        assert_eq!(arena.exit, 426);
        assert!(fixture.sim.combat.actor(HERO).unwrap().frozen);
        assert!(fixture.sim.combat.actor(RIVAL).unwrap().frozen);

        fixture.run(Event::Arena(ArenaEvent::After { tick: 425 }));
        assert!(fixture.sim.arena.matches.contains_key(&match_id));
        fixture.run(Event::Arena(ArenaEvent::After { tick: 426 }));
        assert!(!fixture.sim.arena.matches.contains_key(&match_id));
        for conn in [A, B] {
            let returned = fixture.next_arena(conn);
            assert_eq!(returned["type"], "return");
            assert_eq!(returned["text"], "Rival wins");
            let session = &fixture.sim.sessions[&conn];
            assert_eq!(session.match_id, None);
            assert_eq!(session.region, "town");
            let actor = fixture.sim.combat.actor(session.character_id).unwrap();
            assert_eq!(actor.region.as_deref(), Some("town"));
            assert_eq!(actor.arena_match, None);
            assert!(!actor.frozen);
            assert_eq!(actor.hp, actor.max_hp());
        }
        assert_eq!(
            fixture.sim.world.snapshot(HERO).unwrap().position,
            home_hero
        );
        assert_eq!(
            fixture.sim.world.snapshot(RIVAL).unwrap().position,
            home_rival
        );
        assert_eq!(
            fixture.sim.sessions.keys().copied().collect::<Vec<_>>(),
            vec![A, B, C]
        );
    }

    #[test]
    fn frame_delivery_preserves_session_order() {
        let mut fixture = fixture();
        fixture.run(Event::Tick(TickEvent::CombatFrames {
            tick: 5,
            moving: Vec::new(),
        }));
        assert_eq!(
            fixture.sim.sessions.keys().copied().collect::<Vec<_>>(),
            vec![A, B, C]
        );
    }

    #[test]
    fn retiring_a_participant_restores_the_opponent_and_saves_home() {
        let mut fixture = fixture();
        let home = fixture.sim.world.snapshot(HERO).unwrap().position;
        fixture.start_match();
        fixture.sim.tick = 300;
        fixture.run(Event::Session(SessionEvent::SignOutRequested { conn: A }));
        assert!(!fixture.sim.sessions.contains_key(&A));
        assert_eq!(fixture.sim.sessions[&B].match_id, None);
        assert_eq!(fixture.sim.sessions[&B].region, "town");
        assert!(fixture.sim.arena.matches.is_empty());
        let returned = fixture.next_arena(B);
        assert_eq!(returned["type"], "return");
        assert_eq!(returned["text"], "Rival wins");
        let connection = fixture.sim.store.connect().unwrap();
        let saved: (i64, i64, i64) = connection
            .query_row(
                "SELECT x,z,height FROM characters WHERE id=?1",
                [HERO],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
            )
            .unwrap();
        assert_eq!(
            saved,
            (i64::from(home.x), i64::from(home.y), i64::from(home.height))
        );
    }

    #[test]
    fn transfer_gate_only_accepts_the_current_zone_ready() {
        let mut fixture = fixture();
        fixture.sim.sessions.get_mut(&A).unwrap().transferring = true;
        fixture.packet(A, 2, MessageType::InventoryRequest, Vec::new());
        assert_eq!(fixture.sim.sessions[&A].ack, 0);
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());

        fixture.request(A, 3, 0, 0);
        assert_eq!(fixture.sim.sessions[&A].ack, 0);
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());

        let code = crate::content::regions::code("town");
        fixture.packet(A, 4, MessageType::ZoneReady, vec![code]);
        let session = &fixture.sim.sessions[&A];
        assert!(!session.transferring);
        assert_eq!(session.ack, 4);
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());
    }

    #[test]
    fn countdown_blocks_even_whitelisted_chat() {
        let mut fixture = fixture();
        fixture.start_match();
        fixture.packet(A, 4, MessageType::ChatRequest, requests::encode::chat(""));
        assert_eq!(fixture.sim.sessions[&A].ack, 4);
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());
        fixture.sim.tick = 300;
        fixture.packet(A, 5, MessageType::ChatRequest, requests::encode::chat(""));
        let packet = fixture.next_kind(A, MessageType::ChatMessage);
        let body: Value = wire(&packet);
        assert_eq!(body["channel"], "system");
    }

    #[test]
    fn malformed_combat_packets_are_acknowledged_and_ignored() {
        let mut fixture = fixture();
        fixture.start_match();
        fixture.sim.tick = 300;
        while fixture.packets.get_mut(&A).unwrap().try_recv().is_ok() {}
        // Two bytes cannot be a target id. Java acknowledges the request at the
        // branch and ignores the body instead of closing the connection.
        fixture.packet(A, 14, MessageType::TargetEntityRequest, vec![0, 1]);
        assert_eq!(fixture.sim.sessions[&A].ack, 14);
        assert!(fixture.sim.sessions.contains_key(&A));
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());

        // Duel requests use the same branch and the same silence for a short
        // body. A valid body would be rejected by the arena match gate.
        fixture.packet(A, 15, MessageType::DuelRequest, vec![0, 1]);
        assert_eq!(fixture.sim.sessions[&A].ack, 15);
        assert!(fixture.sim.sessions.contains_key(&A));
    }

    #[test]
    fn defeated_packets_acknowledge_and_inventory_replies_defeated() {
        let mut fixture = fixture();
        let actor = fixture.sim.combat.actor_mut(HERO).unwrap();
        actor.hp = 0;
        actor.dead = true;

        // Java's defeated gate runs before the final disconnect branch, so an
        // otherwise unsupported packet is acknowledged while the hero is down.
        fixture.packet(A, 4, MessageType::Ping, Vec::new());
        assert_eq!(fixture.sim.sessions[&A].ack, 4);
        assert!(fixture.sim.sessions.contains_key(&A));
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());

        fixture.packet(A, 5, MessageType::InventoryRequest, Vec::new());
        let inventory = fixture.next_kind(A, MessageType::InventoryUpdate);
        let body: Value = wire(&inventory);
        assert_eq!(body["message"], "Defeated");
        assert_eq!(inventory.sequence, 5);
        let ground = fixture.next_kind(A, MessageType::GroundUpdate);
        assert_eq!(ground.sequence, 5);
        assert_eq!(
            fixture.sim.sessions[&A].bag_rev,
            fixture.sim.inventories[&HERO].revision()
        );

        fixture.packet(A, 6, MessageType::TeleportRequest, Vec::new());
        let zone = fixture.next_kind(A, MessageType::ZoneUpdate);
        assert_eq!(zone.sequence, 6);
        assert_eq!(zone.payload[0], 0);
        assert!(String::from_utf8_lossy(&zone.payload[1..]).contains("Defeated"));
        assert_eq!(fixture.sim.sessions[&A].ack, 6);
    }

    fn start_survival(fixture: &mut Fixture) -> (i64, Value) {
        fixture.request(A, 1, 6, 0);
        let enter = fixture.next_arena(A);
        assert_eq!(enter["type"], "enter");
        let run_id = fixture.sim.sessions[&A]
            .survival_id
            .expect("survival session");
        (run_id, enter)
    }

    #[test]
    fn survival_entry_spawns_a_timed_private_run() {
        let mut fixture = fixture();
        let (run_id, enter) = start_survival(&mut fixture);
        assert_eq!(enter["title"], "Survival Arena");
        assert_eq!(enter["watch"], false);
        assert_eq!(enter["a"], HERO);
        assert_eq!(enter["b"], 0);
        let first = fixture.sim.combat.actor(HERO).unwrap().arena_match;
        assert_eq!(first, Some(run_id));
        assert_eq!(fixture.sim.sessions[&A].match_id, None);
        assert_eq!(fixture.sim.sessions[&A].region, format!("arena-{run_id}"));
        let run = &fixture.sim.survival.runs[&run_id];
        assert_eq!(run.status, Status::Active);
        assert_eq!(run.deadline, run.started + 6_000);
        assert_eq!(run.slots.len(), 10);
        assert!(run.slots.iter().all(|slot| slot.actor.is_some()));
        let actor = fixture.sim.combat.actor(HERO).unwrap();
        assert_eq!(actor.region.as_deref(), Some("arena"));
        assert!(!actor.frozen);
        let entries = crate::events::handlers::tick::arena_monster_entries(&fixture.sim, run_id);
        assert_eq!(entries.len(), 10);
        assert!(
            entries
                .iter()
                .all(|entry| entry.point.height == 0 && !entry.species.is_empty())
        );
    }

    #[test]
    fn survival_monster_snapshot_carries_the_run_monsters() {
        let mut fixture = fixture();
        let (_, _) = start_survival(&mut fixture);
        fixture.run(Event::Tick(TickEvent::CombatFrames {
            tick: 20,
            moving: Vec::new(),
        }));
        let packet = fixture.next_kind(A, MessageType::MonsterSnapshot);
        assert!(packet.payload.len() >= 10);
        let count = u16::from_be_bytes([packet.payload[8], packet.payload[9]]);
        assert_eq!(count, 10);
    }

    #[test]
    fn survival_damage_and_kills_only_refill_the_same_slot() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        let monster = fixture.sim.survival.runs[&run_id].slots[0].actor.unwrap();
        let events = dispatch(
            &mut fixture.sim,
            Event::Survival(SurvivalEvent::Damage {
                source: HERO,
                target: monster,
                amount: 37,
            }),
        )
        .unwrap();
        assert!(events.is_empty());
        assert_eq!(fixture.sim.survival.runs[&run_id].damage, 37);

        let events = dispatch(
            &mut fixture.sim,
            Event::Survival(SurvivalEvent::Kill {
                run: run_id,
                actor: monster,
                killer: Some(HERO),
            }),
        )
        .unwrap();
        assert_eq!(fixture.sim.survival.runs[&run_id].kills, 1);
        assert_eq!(fixture.sim.survival.runs[&run_id].slots[0].actor, None);
        assert!(matches!(
            events.as_slice(),
            [Event::Survival(SurvivalEvent::Spawn { run, slot })]
                if *run == run_id && *slot == 0
        ));

        fixture.run(events.into_iter().next().unwrap());
        let replacement = fixture.sim.survival.runs[&run_id].slots[0].actor.unwrap();
        assert_ne!(replacement, monster);
        assert_eq!(
            fixture.sim.combat.actor(replacement).unwrap().arena_match,
            Some(run_id)
        );
        assert!(
            fixture.sim.survival.runs[&run_id]
                .slots
                .iter()
                .all(|slot| slot.actor.is_some())
        );
    }

    #[test]
    fn survival_runs_do_not_share_targets() {
        let mut fixture = fixture();
        let (first, _) = start_survival(&mut fixture);
        fixture.request(B, 2, 6, 0);
        let enter = fixture.next_arena(B);
        assert_eq!(enter["type"], "enter");
        let second = fixture.sim.sessions[&B].survival_id.unwrap();
        assert_ne!(first, second);
        let a_monster = fixture.sim.survival.runs[&first].slots[0].actor.unwrap();
        let b_monster = fixture.sim.survival.runs[&second].slots[0].actor.unwrap();
        assert!(fixture.sim.combat.hostile(HERO, a_monster));
        assert!(!fixture.sim.combat.hostile(HERO, b_monster));
        assert!(!fixture.sim.combat.hostile(RIVAL, a_monster));
    }

    #[test]
    fn survival_damage_request_records_the_final_damage() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        let monster = fixture.sim.survival.runs[&run_id].slots[0].actor.unwrap();
        let mut spec = DamageSpec::fixed(1);
        spec.origin = DamageOrigin::Ability {
            action_id: 1,
            key: "test".to_string(),
            hit: 1,
        };
        fixture.run(Event::Combat(CombatEvent::DamageRequested {
            source: HERO,
            target: monster,
            spec,
        }));
        assert!(fixture.sim.survival.runs[&run_id].damage > 0);
    }

    #[test]
    fn survival_finish_sends_the_score_and_ack_returns_to_town() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        let deadline = fixture.sim.survival.runs[&run_id].deadline;
        fixture.sim.tick = deadline;
        fixture.run(Event::Survival(SurvivalEvent::After { tick: deadline }));
        let result = fixture.next_arena(A);
        assert_eq!(result["type"], "survival_result");
        assert_eq!(result["run_id"], run_id as u64);
        assert_eq!(result["result"], 1);
        assert_eq!(result["survival_ms"], 60_000);
        assert_eq!(result["kills"], 0);
        assert_eq!(result["damage"], 0);
        assert_eq!(
            fixture.sim.survival.runs[&run_id].status,
            Status::AwaitingAck
        );
        assert!(
            fixture.sim.survival.runs[&run_id]
                .slots
                .iter()
                .all(|slot| slot.actor.is_none())
        );
        assert!(fixture.sim.combat.actor(HERO).unwrap().frozen);

        fixture.request(A, 2, 7, run_id);
        let returned = fixture.next_arena(A);
        assert_eq!(returned["type"], "return");
        assert!(fixture.sim.survival.runs.is_empty());
        assert_eq!(fixture.sim.sessions[&A].survival_id, None);
        assert_eq!(fixture.sim.sessions[&A].region, "town");
        assert_eq!(fixture.sim.combat.actor(HERO).unwrap().arena_match, None);
    }

    #[test]
    fn survival_death_ends_the_run_as_defeated() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        fixture.sim.tick = 1_234;
        fixture.run(Event::Combat(CombatEvent::Defeated {
            actor: HERO,
            killer: None,
            from_effect: false,
        }));
        let result = fixture.next_arena(A);
        assert_eq!(result["type"], "survival_result");
        assert_eq!(result["result"], 2);
        assert_eq!(result["survival_ms"], 12_340);
        let actor = fixture.sim.combat.actor(HERO).unwrap();
        assert!(!actor.dead);
        assert!(actor.frozen);
        assert_eq!(actor.hp, actor.max_hp());
        assert_eq!(
            fixture.sim.survival.runs[&run_id].status,
            Status::AwaitingAck
        );
    }

    #[test]
    fn survival_result_timeout_returns_the_player_without_an_ack() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        fixture.sim.tick = 6_000;
        fixture.run(Event::Survival(SurvivalEvent::After { tick: 6_000 }));
        let result = fixture.next_arena(A);
        assert_eq!(result["type"], "survival_result");
        fixture.sim.tick = 12_000;
        fixture.run(Event::Survival(SurvivalEvent::SafetyTimeout {
            run: run_id,
        }));
        let returned = fixture.next_arena(A);
        assert_eq!(returned["type"], "return");
        assert!(fixture.sim.survival.runs.is_empty());
        assert_eq!(fixture.sim.sessions[&A].survival_id, None);
    }

    #[test]
    fn survival_blocks_ranked_requests_and_cleans_up_on_retire() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        fixture.request(A, 2, 0, 0);
        assert!(fixture.packets.get_mut(&A).unwrap().try_recv().is_err());

        let mut session = fixture.sim.sessions.shift_remove(&A).unwrap();
        session.expires = 1;
        crate::game::services::session::retire(&mut fixture.sim, &mut session);
        assert!(fixture.sim.survival.runs.get(&run_id).is_none());
        assert_eq!(session.survival_id, None);
        assert_eq!(session.region, "town");
        assert!(
            fixture
                .sim
                .survival
                .runs
                .values()
                .all(|run| run.slots.iter().all(|slot| slot.actor.is_none()))
        );
    }

    #[test]
    fn before_expires_an_offer_when_the_inviter_is_busy() {
        let mut fixture = fixture();
        fixture.request(A, 1, 1, RIVAL);
        let notice = fixture.next_arena(A);
        assert_eq!(notice["type"], "notice");
        let invite = fixture.next_arena(B);
        let offer = invite["id"].as_i64().unwrap();
        fixture.sim.sessions.get_mut(&A).unwrap().transferring = true;
        fixture.run(Event::Arena(ArenaEvent::Before { tick: 1 }));
        assert!(fixture.sim.arena.offers.is_empty());
        let expired = fixture.next_arena(B);
        assert_eq!(expired["type"], "expired");
        assert_eq!(expired["id"], offer);
        let notice = fixture.next_arena(A);
        assert_eq!(notice["type"], "notice");
        assert_eq!(notice["text"], "Challenge expired.");
    }
}
