//! The ranked arena queue and its matches: 1v1, 2v2 and 3v3.
//!
//! Players join at Varric, alone or with their party, and keep playing while
//! they wait. Parties stay on one team and players who queued alone fill the
//! free places. Everyone confirms without learning who the others are, and the
//! match starts. Whoever does not confirm leaves the queue with their party;
//! the others keep their place.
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
use crate::game::services::social;
use crate::game::services::survival;
use crate::ids::ConnId;
use crate::protocol::messages::arena_update::{ArenaMatchView, ArenaPlayer, ArenaUpdate};
use crate::sim::state::Sim;
use indexmap::IndexMap;

const SERVICE: i32 = 118;
const CONFIRM: u64 = 3_000;
const COUNTDOWN: u64 = 300;
const LIMIT: u64 = 30_000;
const EXIT_DELAY: u64 = 125;
/// Millimetres between team mates when the match starts.
const SPACING: i32 = 2_400;
/// The largest team.
const SIZES: usize = 3;
/// How a team of each size can be put together, whole parties first.
const LINEUPS: [&[&[usize]]; SIZES] = [&[&[1]], &[&[2], &[1, 1]], &[&[3], &[2, 1], &[1, 1, 1]]];

/// One player, or a party that stays together.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) struct Entry {
    pub players: Vec<i64>,
    /// Players on each team.
    pub size: usize,
}

/// Two full teams whose players still have to confirm.
#[derive(Debug, Clone)]
pub(crate) struct Offer {
    pub id: i64,
    pub size: usize,
    /// The first team, then the second.
    pub players: Vec<i64>,
    pub confirmed: Vec<bool>,
    pub until: u64,
}

#[derive(Debug, Clone)]
pub(crate) struct ArenaMatch {
    pub id: i64,
    pub size: usize,
    /// The first team, then the second, with their names in the same order.
    pub players: Vec<i64>,
    pub names: Vec<String>,
    /// Players who logged out during the match.
    pub gone: Vec<i64>,
    pub start: u64,
    pub key: String,
    pub title: String,
    pub viewers: Vec<i64>,
    pub exit: u64,
    pub result: String,
}

impl ArenaMatch {
    fn team(&self, side: usize) -> &[i64] {
        &self.players[side * self.size..(side + 1) * self.size]
    }

    fn team_names(&self, side: usize) -> String {
        self.names[side * self.size..(side + 1) * self.size].join(" & ")
    }

    fn side_of(&self, id: i64) -> usize {
        usize::from(!self.team(0).contains(&id))
    }

    fn present(&self) -> Vec<i64> {
        let gone = |id: &&i64| !self.gone.contains(id);
        self.players.iter().filter(gone).copied().collect()
    }
}

#[derive(Debug, Default)]
pub struct Arena {
    /// Longest wait first. An entry stays listed until the match starts, so an
    /// offer that falls through does not cost the others their place.
    pub(crate) queue: Vec<Entry>,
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
    if ((9..=11).contains(&op) || (op == 0 && argument != 0))
        && let Some(session) = sim.sessions.get_mut(&conn)
    {
        session.arena_queue = true;
        // One asks for the team sizes. Older clients send zero or a one with
        // their list.
        session.arena_teams |= match op {
            0 => argument == 2,
            9 | 11 => argument != 0,
            _ => false,
        };
    }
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
    match op {
        2 | 3 => {
            answer(sim, id, argument, op == 2);
            return Vec::new();
        }
        10 => {
            leave_queue(sim, id);
            send(sim, &session, &queue_state(sim, id));
            tell(sim, &session, "You left the arena queue.");
            return Vec::new();
        }
        // The client asks after a login or a map change, which rebuilt its view.
        11 => {
            send(sim, &session, &queue_state(sim, id));
            if let Some(offer) = offered(sim, id)
                && !offer.confirmed[place_of(offer, id)]
            {
                send(sim, &session, &invitation(offer));
            }
            return Vec::new();
        }
        _ => {}
    }
    if op == 7 {
        return Vec::new();
    }
    if !at_desk(sim, id) {
        tell_id(sim, id, "Talk to Varric nearby.");
        return Vec::new();
    }
    if matches!(op, 4 | 6) && offered(sim, id).is_some() {
        tell(sim, &session, "Answer the arena match first.");
        return Vec::new();
    }
    match op {
        0 => list(sim, &session, argument != 0),
        // Older clients send their challenge here. It joins the queue too.
        1 => {
            join(sim, &session, 1, false);
            Vec::new()
        }
        // The team size, plus ten to bring the party.
        9 => {
            match argument {
                0 | 1 => join(sim, &session, 1, false),
                2 | 3 => join(sim, &session, argument as usize, false),
                12 | 13 => join(sim, &session, argument as usize - 10, true),
                _ => {}
            }
            Vec::new()
        }
        4 => watch(sim, &session, argument),
        // Older clients send zero and only understand the short result.
        6 => vec![Event::Survival(SurvivalEvent::Start {
            player: id,
            detailed: argument != 0,
        })],
        8 => {
            survival::ranking(sim, &session);
            Vec::new()
        }
        12 if (1..=SIZES).contains(&(argument as usize)) => {
            ranking(sim, &session, argument as usize);
            Vec::new()
        }
        _ => Vec::new(),
    }
}

fn join(sim: &mut Sim, session: &Session, size: usize, party: bool) {
    let id = session.character_id;
    let mut players = vec![id];
    if party {
        players.extend(social::members(sim, id).into_iter().filter(|m| *m != id));
        if players.len() < 2 {
            tell(sim, session, "You are not in a party.");
            return;
        }
        if players.len() > size {
            let text = format!(
                "Your party has {} players. {size}v{size} takes {size} at most.",
                players.len()
            );
            tell(sim, session, &text);
            return;
        }
    }
    for &player in &players {
        if offered(sim, player).is_some() {
            tell(sim, session, "Answer the arena match first.");
            return;
        }
        let online = sim
            .session_for_character(player)
            .is_some_and(|session| session.expires == 0);
        if !online {
            let text = format!("{} is not online.", hero_name(sim, player));
            tell(sim, session, &text);
            return;
        }
    }
    let mut accounts: Vec<i64> = players
        .iter()
        .filter_map(|id| sim.session_for_character(*id))
        .map(|session| session.account_id)
        .collect();
    accounts.sort_unstable();
    accounts.dedup();
    if accounts.len() < players.len() {
        tell(
            sim,
            session,
            "Two characters of one account cannot fight together.",
        );
        return;
    }
    let same = |entry: &Entry| {
        entry.size == size
            && entry.players.len() == players.len()
            && players.iter().all(|player| entry.players.contains(player))
    };
    if !sim.arena.queue.iter().any(same) {
        // Everyone waits in one queue at a time.
        for player in drop_entries(sim, &players) {
            if !players.contains(&player) {
                send_queue_state(sim, player);
                tell_id(sim, player, "Your party left the arena queue.");
            }
        }
        sim.arena.queue.push(Entry {
            players: players.clone(),
            size,
        });
    }
    let name = hero_name(sim, id);
    for player in players {
        send_queue_state(sim, player);
        let text = if player != id {
            format!("{name} put your party in the {size}v{size} arena queue.")
        } else if size == 1 {
            "You are in the arena queue. Keep playing until an opponent is found.".to_string()
        } else {
            format!(
                "You are in the {size}v{size} arena queue. Keep playing until the teams are full."
            )
        };
        tell_id(sim, player, &text);
    }
}

/// Remove every entry with one of these players. Returns everyone who was in
/// a removed entry.
fn drop_entries(sim: &mut Sim, players: &[i64]) -> Vec<i64> {
    let mut out = Vec::new();
    sim.arena.queue.retain(|entry| {
        let drop = entry.players.iter().any(|id| players.contains(id));
        if drop {
            out.extend(&entry.players);
        }
        !drop
    });
    out
}

/// Take a player out of the queue, and their party with them. An offer they
/// were part of falls through.
fn leave_queue(sim: &mut Sim, id: i64) {
    if let Some(index) = offer_index(sim, id) {
        let offer = sim.arena.offers.remove(index);
        fall_through(sim, &offer, &[id]);
    }
    for player in drop_entries(sim, &[id]) {
        if player != id {
            send_queue_state(sim, player);
            tell_id(sim, player, "Your party left the arena queue.");
        }
    }
}

fn answer(sim: &mut Sim, id: i64, offer_id: i64, confirm: bool) {
    let Some(index) = offer_index(sim, id).filter(|index| sim.arena.offers[*index].id == offer_id)
    else {
        return;
    };
    if !confirm {
        let offer = sim.arena.offers.remove(index);
        fall_through(sim, &offer, &[id]);
        return;
    }
    // `before` starts the match once everyone has confirmed and is free.
    let offer = &mut sim.arena.offers[index];
    let place = place_of(offer, id);
    offer.confirmed[place] = true;
    if offer.confirmed.contains(&false) {
        let text = if offer.size == 1 {
            "Confirmed. Waiting for your opponent."
        } else {
            "Confirmed. Waiting for the other players."
        };
        tell_id(sim, id, text);
    }
}

/// End an offer without a match. `dropped` players leave the queue with their
/// party and the others keep their place. Nobody learns who the others were.
fn fall_through(sim: &mut Sim, offer: &Offer, dropped: &[i64]) {
    let out = drop_entries(sim, dropped);
    for &id in &offer.players {
        send_to_id(sim, id, &ArenaUpdate::Expired { id: offer.id });
        send_queue_state(sim, id);
        let text = if dropped.contains(&id) {
            "You left the arena queue."
        } else if out.contains(&id) {
            "Someone in your party did not confirm. Your party left the arena queue."
        } else if offer.size == 1 {
            "Your opponent did not confirm. You are still in the queue."
        } else {
            "Not everyone confirmed. You are still in the queue."
        };
        tell_id(sim, id, text);
    }
}

fn offer_index(sim: &Sim, id: i64) -> Option<usize> {
    sim.arena
        .offers
        .iter()
        .position(|offer| offer.players.contains(&id))
}

fn offered(sim: &Sim, id: i64) -> Option<&Offer> {
    offer_index(sim, id).map(|index| &sim.arena.offers[index])
}

fn place_of(offer: &Offer, id: i64) -> usize {
    offer
        .players
        .iter()
        .position(|player| *player == id)
        .unwrap_or(0)
}

fn invitation(offer: &Offer) -> ArenaUpdate {
    // Older clients print "<name> challenges you to Eclipse Court."
    ArenaUpdate::Invite {
        id: offer.id,
        name: "Someone from the queue".to_string(),
        until: offer.until,
    }
}

/// Players waiting for one team size.
fn waiting(sim: &Sim, size: usize) -> u16 {
    let entries = sim.arena.queue.iter().filter(|entry| entry.size == size);
    let players: usize = entries.map(|entry| entry.players.len()).sum();
    players.min(usize::from(u16::MAX)) as u16
}

fn queue_state(sim: &Sim, id: i64) -> ArenaUpdate {
    let entry = sim
        .arena
        .queue
        .iter()
        .find(|entry| entry.players.contains(&id));
    let teams = sim
        .session_for_character(id)
        .is_some_and(|session| session.arena_teams);
    if teams {
        return ArenaUpdate::TeamQueue {
            size: entry.map_or(0, |entry| entry.size as u8),
            party: entry.is_some_and(|entry| entry.players.len() > 1),
            waiting: [1, 2, 3].map(|size| waiting(sim, size)),
        };
    }
    ArenaUpdate::QueueState {
        queued: entry.is_some(),
        waiting: waiting(sim, entry.map_or(1, |entry| entry.size)),
    }
}

/// Older clients do not know this message and would drop the connection.
fn send_queue_state(sim: &Sim, id: i64) {
    if let Some(session) = sim.session_for_character(id)
        && session.arena_queue
    {
        send(sim, session, &queue_state(sim, id));
    }
}

/// Start a confirmed match.
fn begin(sim: &mut Sim, offer: &Offer, now: u64) -> Vec<Event> {
    drop_entries(sim, &offer.players);
    if let Err(error) = sim.world.ensure_arena() {
        eprintln!("[arena] loading arena map: {error:#}");
        for &id in &offer.players {
            send_queue_state(sim, id);
            tell_id(sim, id, "The arena is unavailable.");
        }
        return Vec::new();
    }
    let match_id = offer.id;
    let names = offer.players.iter().map(|id| hero_name(sim, *id)).collect();
    let mut arena = ArenaMatch {
        id: match_id,
        size: offer.size,
        players: offer.players.clone(),
        names,
        gone: Vec::new(),
        start: now + COUNTDOWN,
        key: format!("arena-{match_id}"),
        title: String::new(),
        viewers: Vec::new(),
        exit: 0,
        result: String::new(),
    };
    arena.title = format!("{} vs {}", arena.team_names(0), arena.team_names(1));
    sim.arena.matches.insert(match_id, arena);
    for &id in &offer.players {
        send_queue_state(sim, id);
    }
    let mut events = Vec::new();
    for (place, &id) in offer.players.iter().enumerate() {
        let side = if place < offer.size { -1 } else { 1 };
        // Team mates stand side by side.
        let row = 2 * (place % offer.size) as i32 - (offer.size as i32 - 1);
        events.extend(enter_session(sim, id, side, row * SPACING / 2, match_id));
    }
    events
}

/// An entry whose players are all free, with their accounts.
struct Free {
    players: Vec<i64>,
    accounts: Vec<i64>,
}

/// Make offers for the players who have waited longest and are free right now.
/// Someone fighting, travelling or watching a match keeps their place until
/// later, and so does their party.
fn pair(sim: &mut Sim, now: u64) {
    for size in 1..=SIZES {
        if usize::from(waiting(sim, size)) < 2 * size {
            continue;
        }
        let mut free: Vec<Free> = Vec::new();
        for entry in sim.arena.queue.iter().filter(|entry| entry.size == size) {
            let accounts: Vec<i64> = entry
                .players
                .iter()
                .filter(|id| offered(sim, **id).is_none() && available(sim, **id))
                .filter_map(|id| sim.session_for_character(*id))
                .map(|session| session.account_id)
                .collect();
            if accounts.len() == entry.players.len() {
                free.push(Free {
                    players: entry.players.clone(),
                    accounts,
                });
            }
        }
        while !free.is_empty() {
            let Some(mut picks) = line_up(&free, size) else {
                free.remove(0);
                continue;
            };
            let players: Vec<i64> = picks
                .iter()
                .flat_map(|index| free[*index].players.clone())
                .collect();
            picks.sort_unstable();
            for index in picks.into_iter().rev() {
                free.remove(index);
            }
            sim.arena.serial = sim.arena.serial.saturating_add(1);
            let offer = Offer {
                id: sim.arena.serial,
                size,
                confirmed: vec![false; players.len()],
                players,
                until: now + CONFIRM,
            };
            for &id in &offer.players {
                send_to_id(sim, id, &invitation(&offer));
            }
            sim.arena.offers.push(offer);
        }
    }
}

/// The entries for a match with the first one in it, first team first. Teams
/// put together alike come first, so parties meet parties when they can. After
/// that the longest waits win.
fn line_up(free: &[Free], size: usize) -> Option<Vec<usize>> {
    let mut best: Option<((bool, usize), Vec<usize>)> = None;
    for first in LINEUPS[size - 1] {
        if !first.contains(&free[0].players.len()) {
            continue;
        }
        for second in LINEUPS[size - 1] {
            let Some(picks) = fill(free, first, second) else {
                continue;
            };
            let last = picks.iter().copied().max().unwrap_or(0);
            let rank = (first != second, last);
            if best.as_ref().is_none_or(|(other, _)| rank < *other) {
                best = Some((rank, picks));
            }
        }
    }
    best.map(|(_, picks)| picks)
}

/// The oldest entries of the wanted lengths. One account never plays twice in
/// a match.
fn fill(free: &[Free], first: &[usize], second: &[usize]) -> Option<Vec<usize>> {
    let mut picks: Vec<usize> = Vec::new();
    let mut accounts: Vec<i64> = Vec::new();
    // The first entry always plays, in the place of its length.
    let anchor = first
        .iter()
        .position(|length| *length == free[0].players.len())?;
    for (place, length) in first.iter().chain(second).enumerate() {
        let index = if place == anchor {
            0
        } else {
            (1..free.len()).find(|index| {
                let entry = &free[*index];
                entry.players.len() == *length
                    && !picks.contains(index)
                    && !entry.accounts.iter().any(|account| {
                        accounts.contains(account) || free[0].accounts.contains(account)
                    })
            })?
        };
        picks.push(index);
        accounts.extend(&free[index].accounts);
    }
    Some(picks)
}

/// A party that lost a member since it queued no longer plays together.
fn check_parties(sim: &mut Sim) {
    let changed: Vec<i64> = sim
        .arena
        .queue
        .iter()
        .filter(|entry| entry.players.len() > 1 && offered(sim, entry.players[0]).is_none())
        .filter(|entry| {
            let party = social::party_of(sim, entry.players[0]);
            party.is_none()
                || entry
                    .players
                    .iter()
                    .any(|id| social::party_of(sim, *id) != party)
        })
        .map(|entry| entry.players[0])
        .collect();
    if changed.is_empty() {
        return;
    }
    for id in drop_entries(sim, &changed) {
        send_queue_state(sim, id);
        tell_id(sim, id, "Your party changed, so it left the arena queue.");
    }
}

fn ranking(sim: &Sim, session: &Session, size: usize) {
    match sim.store.arena_team_ranking(size) {
        Ok(rows) => send(
            sim,
            session,
            &ArenaUpdate::Ranking {
                size: size as u8,
                rows,
            },
        ),
        Err(error) => {
            eprintln!("[arena] rankings: {error:#}");
            tell(sim, session, "Rankings unavailable.");
        }
    }
}

fn watch(sim: &mut Sim, session: &Session, match_id: i64) -> Vec<Event> {
    let id = session.character_id;
    let unavailable = sim
        .arena
        .matches
        .get(&match_id)
        .is_none_or(|arena| arena.exit != 0)
        || offered(sim, id).is_some();
    if unavailable {
        tell(sim, session, "Match unavailable.");
        return Vec::new();
    }
    if let Err(error) = sim.world.ensure_arena() {
        eprintln!("[arena] loading arena map: {error:#}");
        tell(sim, session, "Match unavailable.");
        return Vec::new();
    }
    enter_session(sim, id, 0, 0, match_id)
}

/// `queue_client` sent a number with its request and draws the queue itself. An
/// older client only offers its challenge button when someone is listed.
fn list(sim: &mut Sim, session: &Session, queue_client: bool) -> Vec<Event> {
    let players = if queue_client {
        send(sim, session, &queue_state(sim, session.character_id));
        Vec::new()
    } else {
        vec![ArenaPlayer {
            id: 0,
            name: "Join the arena queue".to_string(),
        }]
    };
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

/// Start confirmed matches, end offers nobody confirmed, then make new ones.
pub(crate) fn before(sim: &mut Sim, now: u64) -> Vec<Event> {
    let mut events = Vec::new();
    for offer in std::mem::take(&mut sim.arena.offers) {
        let missing: Vec<i64> = offer
            .players
            .iter()
            .zip(&offer.confirmed)
            .filter(|(id, confirmed)| !**confirmed || !available(sim, **id))
            .map(|(id, _)| *id)
            .collect();
        if missing.is_empty() {
            events.extend(begin(sim, &offer, now));
        } else if now >= offer.until {
            fall_through(sim, &offer, &missing);
        } else {
            sim.arena.offers.push(offer);
        }
    }
    check_parties(sim);
    pair(sim, now);
    events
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
        let [a_dead, b_dead] = [0, 1].map(|side| wiped(sim, &arena, side));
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

/// Java `Arena.retire`: leave the queue, then restore or settle
/// its match. The session may already be detached from `sim.sessions`.
pub(crate) fn retire(sim: &mut Sim, session: &mut Session) {
    let id = session.character_id;
    leave_queue(sim, id);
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
        let side = arena.side_of(id);
        if let Some(arena) = sim.arena.matches.get_mut(&match_id) {
            arena.gone.push(id);
        }
        let rest = sim.arena.matches[&match_id].clone();
        if !wiped(sim, &rest, side) {
            // The team fights on without them.
            depart(sim, &rest, id);
            restore_session(sim, session, "");
            return;
        }
        resolve_match(sim, match_id, if side == 0 { -1 } else { 1 });
    }
    finish_match(sim, match_id, Some(session));
}

/// Tell the others that a player left and stop attacks on them.
fn depart(sim: &mut Sim, arena: &ArenaMatch, id: i64) {
    let text = format!("{} left the match.", hero_name(sim, id));
    for other in arena.present() {
        let chasing = sim
            .combat
            .actor(other)
            .is_some_and(|actor| actor.target == Some(id));
        if chasing {
            let events = cleanup::cancel(sim, other);
            stop_events_now(sim, events);
        }
        tell_id(sim, other, &text);
    }
}

/// True when nobody on this team can fight any more.
fn wiped(sim: &Sim, arena: &ArenaMatch, side: usize) -> bool {
    arena
        .team(side)
        .iter()
        .all(|id| arena.gone.contains(id) || participant_dead(sim, *id))
}

fn participant_dead(sim: &Sim, id: i64) -> bool {
    sim.combat.actor(id).map_or_else(
        || sim.heroes.get(&id).is_none_or(|hero| hero.unit.hp <= 0),
        |actor| actor.dead || actor.hp <= 0,
    )
}

fn settle_match(sim: &mut Sim, arena: &ArenaMatch, now: u64) -> Vec<Event> {
    let mut events = Vec::new();
    for id in arena.present() {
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
    let mut result = if score == 0 {
        "Draw".to_string()
    } else {
        let names = arena.team_names(usize::from(score < 0));
        format!("{names} {}", if arena.size == 1 { "wins" } else { "win" })
    };
    if let Err(error) = sim
        .store
        .rate_arena(arena.team(0), arena.team(1), i64::from(score))
    {
        eprintln!("[arena] rating: {error:#}");
        result.push_str(" \u{00B7} rating unavailable");
    }
    if let Some(arena) = sim.arena.matches.get_mut(&match_id) {
        arena.result = result;
    }
}

/// Finish a match: remove it, restore viewers first, then both teams.
/// `detached` is the retiring session when it is no longer in `sim.sessions`.
fn finish_match(sim: &mut Sim, match_id: i64, mut detached: Option<&mut Session>) {
    let Some(arena) = sim.arena.matches.shift_remove(&match_id) else {
        if let Some(session) = detached {
            restore_session(sim, session, "");
        }
        return;
    };
    let result = arena.result.clone();
    let mut players = arena.present();
    if let Some(session) = detached.as_deref()
        && !players.contains(&session.character_id)
    {
        players.push(session.character_id);
    }
    for viewer in arena.viewers {
        if let Some((index, key, mut session)) = take_session(sim, viewer) {
            restore_session(sim, &mut session, &result);
            sim.sessions.shift_insert(index, key, session);
        }
    }
    for id in players {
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

fn enter_session(sim: &mut Sim, id: i64, side: i32, aside: i32, match_id: i64) -> Vec<Event> {
    let Some((index, key, mut session)) = take_session(sim, id) else {
        return Vec::new();
    };
    let events = enter_taken(sim, &mut session, side, aside, match_id);
    sim.sessions.shift_insert(index, key, session);
    events
}

fn enter_taken(
    sim: &mut Sim,
    session: &mut Session,
    side: i32,
    aside: i32,
    match_id: i64,
) -> Vec<Event> {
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
    let events = enter_arena(sim, session, (side, aside), key, match_id, viewing);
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
/// `place` is the side of the court and the millimetres beside its middle.
pub(crate) fn enter_arena(
    sim: &mut Sim,
    session: &mut Session,
    place: (i32, i32),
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
    if let Err(error) = sim.world.enter_court(id, place) {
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
    actor.arena_team = place.0.signum() as i8;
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
    let teams = [0, 1].map(|side| {
        let start = side * arena.size;
        (start..start + arena.size)
            .map(|place| ArenaPlayer {
                id: arena.players[place],
                name: arena.names[place].clone(),
            })
            .collect()
    });
    let message = ArenaUpdate::Enter {
        title: arena.title.clone(),
        start: arena.start,
        end: arena.start + LIMIT,
        watch: session.viewing,
        a: arena.team(0)[0],
        b: arena.team(1)[0],
        // Older clients would drop the connection over the teams.
        teams: session.arena_teams.then_some(teams),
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

    fn queued(fixture: &Fixture) -> Vec<i64> {
        let entries = fixture.sim.arena.queue.iter();
        entries.flat_map(|entry| entry.players.clone()).collect()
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

        /// Another player at the desk. The connection is the character plus six.
        fn recruit(&mut self, id: i64) -> ConnId {
            let conn = ConnId(id as u64 + 6);
            let name = format!("Extra{id}");
            let connection = self.sim.store.connect().unwrap();
            connection
                .execute(
                    "INSERT INTO accounts(id,username,password) VALUES(?1,?2,'')",
                    params![id, name],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO characters(id,account_id,name,region,look) VALUES(?1,?1,?2,'town',0)",
                    params![id, name],
                )
                .unwrap();
            drop(connection);
            let (out, receiver) = tokio::sync::mpsc::unbounded_channel();
            self.sim.registry.register(conn, out);
            self.packets.insert(conn, receiver);
            assert_eq!(self.sim.world.spawn(id, "town"), WorldResult::Spawned);
            self.sim.sessions.insert(
                conn,
                crate::game::models::session::Session::new(
                    conn,
                    id,
                    name.clone(),
                    id,
                    name.clone(),
                    "town".to_string(),
                    0,
                ),
            );
            let mut actor = Combatant::new_hero(id, name, Some(Point::new(0, 0, 0)));
            actor.region = Some("town".to_string());
            self.sim.combat.insert_actor(actor);
            self.sim
                .inventories
                .insert(id, Inventory::new(id, Bag::default()));
            walk_to_desk(&mut self.sim, id);
            conn
        }

        /// Pair, let everyone confirm and start the match.
        fn begin_offer(&mut self) -> i64 {
            self.pass();
            let offer = self.sim.arena.offers[0].clone();
            for id in &offer.players {
                self.request(ConnId(*id as u64 + 6), 20, 2, offer.id);
            }
            self.pass();
            assert!(self.sim.arena.matches.contains_key(&offer.id));
            offer.id
        }

        /// One server tick's worth of queue work.
        fn pass(&mut self) {
            let tick = self.sim.tick;
            self.run(Event::Arena(ArenaEvent::Before { tick }));
        }

        fn silent(&mut self, conn: ConnId) -> bool {
            self.packets.get_mut(&conn).unwrap().try_recv().is_err()
        }

        fn drain(&mut self) {
            for receiver in self.packets.values_mut() {
                while receiver.try_recv().is_ok() {}
            }
        }

        fn start_match(&mut self) -> i64 {
            self.request(A, 1, 9, 0);
            assert_eq!(self.next_arena(A)["queued"], true);
            assert_eq!(self.next_arena(A)["type"], "notice");
            self.request(B, 2, 9, 0);
            assert_eq!(self.next_arena(B)["waiting"], 2);
            assert_eq!(self.next_arena(B)["type"], "notice");
            self.pass();
            let invite = self.next_arena(A);
            assert_eq!(invite["type"], "invite");
            assert_eq!(invite["name"], "Someone from the queue");
            let offer = invite["id"].as_i64().unwrap();
            assert_eq!(self.next_arena(B)["id"], offer);

            self.request(A, 3, 2, offer);
            assert_eq!(
                self.next_arena(A)["text"],
                "Confirmed. Waiting for your opponent."
            );
            self.request(B, 3, 2, offer);
            self.pass();
            for conn in [A, B] {
                assert_eq!(self.next_arena(conn)["queued"], false);
            }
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
        for id in [HERO, RIVAL, OBSERVER] {
            walk_to_desk(sim, id);
        }
    }

    fn walk_to_desk(sim: &mut Sim, id: i64) {
        let target = sim
            .world
            .npcs("town")
            .and_then(|layout| layout.service(118))
            .expect("town arena service");
        let map = sim.world.map("town").unwrap();
        let cell = map.nearest(target, 2100, 750);
        assert!(cell >= 0);
        let point = map.point(cell);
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

    fn defeat(fixture: &mut Fixture, actor: i64, killer: i64) {
        fixture.run(Event::Combat(CombatEvent::Defeated {
            actor,
            killer: Some(killer),
            from_effect: false,
        }));
        let tick = fixture.sim.tick;
        fixture.run(Event::Arena(ArenaEvent::After { tick }));
    }

    #[test]
    fn four_solo_players_fight_two_against_two() {
        let mut fixture = fixture();
        fixture.recruit(4);
        for id in 1..=4 {
            fixture.request(ConnId(id + 6), 1, 9, 2);
        }
        let match_id = fixture.begin_offer();
        assert!(queued(&fixture).is_empty());
        fixture.sim.tick = 300;
        let arena = fixture.sim.arena.matches[&match_id].clone();
        assert_eq!(arena.players, [1, 2, 3, 4]);
        assert_eq!(arena.title, "Hero & Rival vs Observer & Extra4");
        let combat = &fixture.sim.combat;
        assert!(!combat.hostile(1, 2) && !combat.hostile(3, 4));
        for (a, b) in [(1, 3), (1, 4), (2, 3), (2, 4)] {
            assert!(combat.hostile(a, b) && combat.hostile(b, a));
        }
        let spot = |id: i64| fixture.sim.world.snapshot(id).unwrap().position;
        assert!((spot(1).x - spot(2).x).abs() > 1_500, "side by side");
        assert!(spot(1).y < -19_000 && spot(2).y < -19_000 && spot(3).y > 19_000);
        let frame = crate::game::combat::frame::build(
            &mut fixture.sim,
            &arena.key,
            1,
            Arc::new(Vec::new()),
        );
        assert_eq!(frame.heroes[&2].hostile, Some(false));
        assert_eq!(frame.heroes[&3].hostile, Some(true));
        // Team mates cannot hurt each other.
        let before = fixture.sim.combat.actor(2).unwrap().hp;
        fixture.run(Event::Combat(CombatEvent::DamageRequested {
            source: 1,
            target: 2,
            spec: DamageSpec::fixed(25),
        }));
        assert_eq!(fixture.sim.combat.actor(2).unwrap().hp, before);

        // One loss does not end it, and the fallen stay down.
        defeat(&mut fixture, 1, 3);
        assert_eq!(fixture.sim.arena.matches[&match_id].exit, 0);
        fixture.sim.tick = 2_000;
        fixture.run(Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }));
        assert!(fixture.sim.combat.actor(1).unwrap().dead);
        defeat(&mut fixture, 3, 2);
        assert_eq!(fixture.sim.arena.matches[&match_id].exit, 0);
        defeat(&mut fixture, 4, 2);
        let arena = &fixture.sim.arena.matches[&match_id];
        assert_eq!(arena.result, "Hero & Rival win");
        let tick = arena.exit;
        fixture.run(Event::Arena(ArenaEvent::After { tick }));
        for id in 1..=4 {
            assert_eq!(fixture.sim.sessions[&ConnId(id + 6)].region, "town");
            let actor = fixture.sim.combat.actor(id as i64).unwrap();
            assert!(!actor.dead && !actor.frozen && actor.arena_team == 0);
        }
        // Team fights have a ladder of their own.
        assert!(fixture.sim.store.arena_ranking().unwrap().is_empty());
        let ladder = fixture.sim.store.arena_team_ranking(2).unwrap();
        let rows: Vec<_> = ladder
            .iter()
            .map(|row| (row.name.as_str(), row.rating))
            .collect();
        assert_eq!(
            rows,
            [
                ("Hero", 1016),
                ("Rival", 1016),
                ("Observer", 984),
                ("Extra4", 984)
            ]
        );
        assert!(fixture.sim.store.arena_team_ranking(3).unwrap().is_empty());
    }

    #[test]
    fn a_party_stays_together_and_solo_players_fill_the_teams() {
        let mut fixture = fixture();
        for id in 4..=6 {
            fixture.recruit(id);
        }
        for id in 1..=2 {
            fixture.request(ConnId(id + 6), 1, 9, 3);
        }
        social::form_party(&mut fixture.sim, &[3, 5]);
        fixture.request(C, 1, 9, 13);
        assert_eq!(queued(&fixture), [1, 2, 3, 5]);
        fixture.request(ConnId(10), 1, 9, 3);
        fixture.pass();
        assert!(fixture.sim.arena.offers.is_empty(), "five players");
        fixture.request(ConnId(12), 1, 9, 3);
        let match_id = fixture.begin_offer();
        let arena = &fixture.sim.arena.matches[&match_id];
        assert_eq!(arena.side_of(3), arena.side_of(5));
        assert_eq!(arena.players.len(), 6);
    }

    #[test]
    fn parties_meet_parties_when_they_can() {
        let mut fixture = fixture();
        for id in 4..=6 {
            fixture.recruit(id);
        }
        social::form_party(&mut fixture.sim, &[1, 2]);
        social::form_party(&mut fixture.sim, &[5, 6]);
        fixture.request(A, 1, 9, 12);
        fixture.request(C, 1, 9, 2);
        fixture.request(ConnId(10), 1, 9, 2);
        fixture.request(ConnId(12), 1, 9, 12);
        fixture.pass();
        assert_eq!(fixture.sim.arena.offers[0].players, [1, 2, 6, 5]);
        assert_eq!(fixture.sim.arena.offers.len(), 1);
    }

    #[test]
    fn a_party_queues_and_leaves_as_one() {
        let mut fixture = fixture();
        fixture.recruit(4);
        fixture.request(A, 1, 9, 12);
        assert_eq!(fixture.next_arena(A)["text"], "You are not in a party.");
        social::form_party(&mut fixture.sim, &[1, 2, 3]);
        fixture.request(A, 2, 9, 12);
        assert_eq!(
            fixture.next_arena(A)["text"],
            "Your party has 3 players. 2v2 takes 2 at most."
        );
        assert!(queued(&fixture).is_empty());
        fixture.request(A, 3, 9, 13);
        let state = fixture.next_arena(A);
        assert_eq!(state["type"], "team_queue");
        assert_eq!((&state["size"], &state["party"]), (&3.into(), &true.into()));
        assert_eq!(state["waiting"], serde_json::json!([0, 0, 3]));
        assert_eq!(
            fixture.next_arena(B)["text"],
            "Hero put your party in the 3v3 arena queue."
        );
        fixture.request(B, 4, 10, 0);
        assert!(queued(&fixture).is_empty());

        // Losing a member ends the entry too.
        fixture.request(A, 5, 9, 13);
        fixture.pass();
        assert_eq!(queued(&fixture).len(), 3);
        fixture.run(Event::Session(SessionEvent::SignOutRequested { conn: C }));
        fixture.pass();
        assert!(queued(&fixture).is_empty());

        // Everyone keeps their place but the one who declines, and their party.
        fixture.recruit(5);
        fixture.request(A, 6, 9, 12);
        for conn in [10, 11] {
            fixture.request(ConnId(conn), 1, 9, 2);
        }
        fixture.pass();
        let offer = fixture.sim.arena.offers[0].id;
        fixture.request(B, 7, 3, offer);
        assert_eq!(queued(&fixture), [4, 5]);
    }

    #[test]
    fn a_team_fights_on_when_a_player_logs_out() {
        let mut fixture = fixture();
        fixture.recruit(4);
        for id in 1..=4 {
            fixture.request(ConnId(id + 6), 1, 9, 2);
        }
        let match_id = fixture.begin_offer();
        fixture.sim.tick = 300;
        fixture.sim.combat.actor_mut(3).unwrap().target = Some(1);
        fixture.run(Event::Session(SessionEvent::SignOutRequested { conn: A }));
        assert_eq!(fixture.sim.arena.matches[&match_id].exit, 0);
        assert_eq!(fixture.sim.arena.matches[&match_id].gone, [1]);
        assert_eq!(fixture.sim.combat.actor(3).unwrap().target, None);
        assert_eq!(fixture.sim.sessions[&B].match_id, Some(match_id));
        // The last one of the team ends the match by leaving.
        fixture.run(Event::Session(SessionEvent::SignOutRequested { conn: B }));
        assert!(fixture.sim.arena.matches.is_empty());
        assert_eq!(fixture.sim.sessions[&C].region, "town");
        let ladder = fixture.sim.store.arena_team_ranking(2).unwrap();
        assert_eq!(ladder.iter().map(|row| row.losses).sum::<i64>(), 2);
    }

    #[test]
    fn clients_that_know_teams_get_them() {
        let mut fixture = fixture();
        fixture.request(A, 1, 0, 2);
        assert_eq!(fixture.next_arena(A)["type"], "team_queue");
        assert_eq!(fixture.next_arena(A)["type"], "list");
        fixture.request(A, 2, 9, 1);
        fixture.request(B, 2, 9, 0);
        fixture.drain();
        fixture.begin_offer();
        loop {
            let message = fixture.next_arena(A);
            if message["type"] == "enter" {
                let teams = serde_json::json!([[[1, "Hero"]], [[2, "Rival"]]]);
                assert_eq!(message["teams"], teams);
                break;
            }
        }
        fixture.request(C, 1, 12, 2);
        let board = fixture.next_arena(C);
        assert_eq!(
            (&board["type"], &board["size"]),
            (&"ranking".into(), &2.into())
        );
    }

    #[test]
    fn queues_confirms_and_enters_both_sides() {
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
    fn declining_or_ignoring_costs_only_that_player_their_place() {
        let mut fixture = fixture();
        for (conn, sequence) in [(A, 1), (B, 2), (C, 3)] {
            fixture.request(conn, sequence, 9, 0);
        }
        fixture.pass();
        let offer = fixture.sim.arena.offers[0].clone();
        assert_eq!(offer.players, [HERO, RIVAL], "longest wait first");
        fixture.drain();

        // The rival declines. The hero keeps the first place, learns no name
        // and is paired with the observer.
        fixture.request(A, 4, 2, offer.id);
        fixture.request(B, 5, 3, offer.id);
        assert_eq!(fixture.next_arena(A)["type"], "notice");
        assert_eq!(fixture.next_arena(A)["type"], "expired");
        assert_eq!(fixture.next_arena(A)["queued"], true);
        assert_eq!(
            fixture.next_arena(A)["text"],
            "Your opponent did not confirm. You are still in the queue."
        );
        assert_eq!(fixture.next_arena(B)["type"], "expired");
        assert_eq!(fixture.next_arena(B)["queued"], false);
        assert_eq!(queued(&fixture), vec![HERO, OBSERVER]);
        fixture.pass();
        let offer = fixture.sim.arena.offers[0].clone();
        assert_eq!(offer.players, [HERO, OBSERVER]);

        // Only the hero confirms in time.
        fixture.request(A, 6, 2, offer.id);
        fixture.sim.tick = offer.until - 1;
        fixture.pass();
        assert_eq!(fixture.sim.arena.offers.len(), 1);
        fixture.sim.tick = offer.until;
        fixture.pass();
        assert!(fixture.sim.arena.offers.is_empty());
        assert!(fixture.sim.arena.matches.is_empty());
        assert_eq!(queued(&fixture), vec![HERO]);
    }

    #[test]
    fn queue_waits_for_players_who_are_away_or_busy() {
        let mut fixture = fixture();
        fixture.request(A, 1, 9, 0);
        fixture.request(B, 2, 9, 0);
        // Leaving the desk is fine, being down is not.
        fixture.sim.combat.actor_mut(RIVAL).unwrap().hp = 0;
        fixture.pass();
        assert!(fixture.sim.arena.offers.is_empty());
        assert_eq!(queued(&fixture), vec![HERO, RIVAL]);
        fixture.sim.combat.actor_mut(RIVAL).unwrap().hp = 100;
        fixture.pass();
        let offer = fixture.sim.arena.offers[0].clone();

        // Both confirmed, but the match holds until both are free.
        fixture.request(A, 3, 2, offer.id);
        fixture.request(B, 4, 2, offer.id);
        fixture.sim.combat.actor_mut(HERO).unwrap().hp = 0;
        fixture.pass();
        assert!(fixture.sim.arena.matches.is_empty());
        fixture.sim.combat.actor_mut(HERO).unwrap().hp = 100;
        fixture.pass();
        assert_eq!(fixture.sim.arena.matches.len(), 1);
        assert!(fixture.sim.arena.queue.is_empty());
    }

    #[test]
    fn leaving_or_logging_out_ends_the_pairing() {
        let mut fixture = fixture();
        fixture.request(A, 1, 9, 0);
        fixture.request(A, 2, 9, 0);
        assert_eq!(queued(&fixture), vec![HERO], "no double entry");
        fixture.request(A, 3, 10, 0);
        assert!(fixture.sim.arena.queue.is_empty());

        fixture.request(A, 4, 9, 0);
        fixture.request(B, 5, 9, 0);
        fixture.pass();
        fixture.drain();
        // A rebuilt client gets its state and the open question again.
        fixture.request(B, 6, 11, 0);
        assert_eq!(fixture.next_arena(B)["queued"], true);
        assert_eq!(fixture.next_arena(B)["type"], "invite");
        // Survival would make the player unable to confirm.
        fixture.request(B, 7, 6, 1);
        assert_eq!(
            fixture.next_arena(B)["text"],
            "Answer the arena match first."
        );

        fixture.run(Event::Session(SessionEvent::SignOutRequested { conn: A }));
        assert!(fixture.sim.arena.offers.is_empty());
        assert_eq!(queued(&fixture), vec![RIVAL]);
        assert_eq!(fixture.next_arena(B)["type"], "expired");
    }

    #[test]
    fn older_clients_can_queue_without_unknown_messages() {
        let mut fixture = fixture();
        fixture.request(A, 1, 0, 0);
        let list = fixture.next_arena(A);
        assert_eq!(list["type"], "list");
        assert_eq!(list["players"][0]["name"], "Join the arena queue");
        fixture.request(A, 2, 1, 0);
        assert_eq!(fixture.next_arena(A)["type"], "notice");
        fixture.request(B, 3, 1, 0);
        fixture.pass();
        let offer = fixture.next_arena(A);
        assert_eq!(offer["type"], "invite");
        fixture.request(B, 4, 3, offer["id"].as_i64().unwrap());
        assert_eq!(fixture.next_arena(A)["type"], "expired");
        assert_eq!(fixture.next_arena(A)["type"], "notice");
        assert!(fixture.silent(A));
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
    fn survival_stats_reach_the_player_and_the_leaderboard() {
        let mut fixture = fixture();
        let items = fixture.sim.catalogs.items.clone();
        fixture.sim.inventories.get_mut(&HERO).unwrap().bag = Bag::starter(&items).unwrap();
        fixture.request(A, 1, 6, 1);
        assert_eq!(fixture.next_arena(A)["type"], "enter");
        let run_id = fixture.sim.sessions[&A].survival_id.unwrap();
        let monster = fixture.sim.survival.runs[&run_id].slots[0].actor.unwrap();
        for (source, target, amount) in [
            (HERO, monster, 30),
            (HERO, monster, 45),
            (monster, HERO, 12),
            (monster, HERO, 8),
            (monster, RIVAL, 99),
        ] {
            fixture.run(Event::Survival(SurvivalEvent::Damage {
                source,
                target,
                amount,
            }));
        }
        let deadline = fixture.sim.survival.runs[&run_id].deadline;
        fixture.sim.tick = deadline;
        fixture.run(Event::Survival(SurvivalEvent::After { tick: deadline }));
        let stats = fixture.next_arena(A);
        assert_eq!(stats["type"], "survival_stats");
        assert_eq!(stats["damage"], 75);
        assert_eq!(stats["highest_hit"], 45);
        assert_eq!(stats["damage_taken"], 20);
        assert_eq!(stats["survival_ms"], 60_000);
        assert_eq!(stats["place"], 1);
        fixture.request(A, 2, 7, run_id);
        assert_eq!(fixture.next_arena(A)["type"], "return");

        fixture.request(A, 3, 8, 0);
        let board = fixture.next_arena(A);
        assert_eq!(board["type"], "survival_ranking");
        assert_eq!(board["rows"].as_array().unwrap().len(), 1);
        assert_eq!(board["rows"][0]["name"], "Hero");
        assert_eq!(board["rows"][0]["damage"], 75);
        assert_eq!(
            board["rows"][0]["gear"],
            serde_json::json!([["main_hand", "arming_sword", 1]])
        );
    }

    #[test]
    fn survival_counts_monster_hits_as_damage_taken() {
        let mut fixture = fixture();
        let (run_id, _) = start_survival(&mut fixture);
        let monster = fixture.sim.survival.runs[&run_id].slots[0].actor.unwrap();
        fixture.run(Event::Combat(CombatEvent::DamageRequested {
            source: monster,
            target: HERO,
            spec: DamageSpec::fixed(25),
        }));
        let run = &fixture.sim.survival.runs[&run_id];
        assert!(run.taken > 0);
        assert_eq!(run.damage, 0);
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
}
