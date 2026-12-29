//! Parties, invitations, inspect replies, and direct trades.
//!
//! This mirrors Java `Social`. The service owns the live party, invite, and
//! trade state; session request handlers and the tick listener are the only
//! callers. Packets use the session's current acknowledgement sequence.

use std::collections::{BTreeMap, HashMap, HashSet};

use serde::Serialize;

use crate::game::combat::core::actions::{combat_position, inspectable};
use crate::game::combat::core::geometry::distance;
use crate::game::combat::core::stats::Stat;
use crate::game::models::inventory::{
    BAG, Bag, BagItem, numbered, require, store_item,
};
use crate::protocol::messages::chat_message::ChatMessage;
use crate::protocol::messages::social_update::SocialUpdate;
use crate::protocol::requests::{SocialRequest as Request, social as parse_request};
use crate::sim::state::Sim;
use crate::storage::store::TradeSide;

const PARTY_LIMIT: usize = 5;
const INVITE_MS: u64 = 3000;
/// An open trade closes this long after its last change.
const TRADE_MS: u64 = 6000;
const OFFER_LIMIT: usize = 14;

#[derive(Debug, Clone, Serialize, Default)]
pub struct Offer {
    pub(crate) items: Vec<(String, BagItem)>,
    pub(crate) gold: i64,
    pub(crate) revision: i64,
    pub(crate) frozen: bool,
    pub(crate) edited: i64,
}

pub(crate) fn reserved(sim: &Sim, id: i64) -> bool {
    sim.social
        .trades
        .get(&id)
        .is_some_and(|t| t.offers[&id].frozen)
}

#[derive(Debug, Clone)]
pub struct Invite {
    pub from: i64,
    pub until: u64,
}

#[derive(Debug, Clone)]
pub struct Trade {
    pub a: i64,
    pub b: i64,
    pub version: i64,
    pub until: u64,
    pub offers: HashMap<i64, Offer>,
    pub agreed: HashSet<i64>,
}

impl Trade {
    fn other(&self, id: i64) -> i64 {
        if id == self.a { self.b } else { self.a }
    }
}

#[derive(Debug, Default)]
pub struct Social {
    parties: HashMap<u64, Vec<i64>>,
    next_party: u64,
    invites: HashMap<i64, Invite>,
    /// Trade requests waiting for an answer, by the character asked.
    asks: HashMap<i64, Invite>,
    trades: HashMap<i64, Trade>,
    serial: i64,
}

/// Resolve the party id held by a character. The legacy hero is the Java
/// authority; the combat actor mirrors it for hostility checks.
pub(crate) fn party_of(sim: &Sim, id: i64) -> Option<u64> {
    sim.heroes
        .get(&id)
        .and_then(|hero| hero.party)
        .or_else(|| sim.combat.actor(id).and_then(|actor| actor.party))
}

/// Everyone in this character's party, or nobody.
pub(crate) fn members(sim: &Sim, id: i64) -> Vec<i64> {
    party_of(sim, id)
        .and_then(|party| sim.social.parties.get(&party).cloned())
        .unwrap_or_default()
}

fn set_party(sim: &mut Sim, id: i64, party: Option<u64>) {
    if let Some(hero) = sim.heroes.get_mut(&id) {
        hero.party = party;
    }
    if let Some(actor) = sim.combat.actor_mut(id) {
        actor.party = party;
    }
}

#[cfg(test)]
pub(crate) fn form_party(sim: &mut Sim, members: &[i64]) {
    sim.social.next_party += 1;
    let party = sim.social.next_party;
    sim.social.parties.insert(party, members.to_vec());
    for id in members {
        set_party(sim, *id, Some(party));
    }
}

fn hero_name(sim: &Sim, id: i64) -> String {
    sim.heroes
        .get(&id)
        .map(|hero| hero.name.clone())
        .or_else(|| {
            sim.session_for_character(id)
                .map(|session| session.character_name.clone())
        })
        .unwrap_or_default()
}

fn available(sim: &Sim, id: i64) -> bool {
    let Some(session) = sim.session_for_character(id) else {
        return false;
    };
    if session.expires != 0 || session.transferring || session.in_arena() {
        return false;
    }
    let hp = sim
        .combat
        .actor(id)
        .map(|actor| actor.hp)
        .or_else(|| sim.heroes.get(&id).map(|hero| hero.unit.hp));
    hp.is_some_and(|hp| hp > 0)
}

fn combat_idle(sim: &Sim, id: i64, tick: i64) -> bool {
    sim.combat
        .actor(id)
        .is_some_and(|actor| tick >= actor.engaged_until as i64 && actor.opponent.is_none())
}

fn near(sim: &Sim, a: i64, b: i64, tick: i64) -> bool {
    if a == b || !available(sim, a) || !available(sim, b) {
        return false;
    }
    let same_region = sim
        .session_for_character(a)
        .zip(sim.session_for_character(b))
        .is_some_and(|(left, right)| left.region == right.region);
    if !same_region || !combat_idle(sim, a, tick) || !combat_idle(sim, b, tick) {
        return false;
    }
    match (combat_position(sim, a), combat_position(sim, b)) {
        (Some(from), Some(to)) => distance(from, to) <= 6.0,
        _ => false,
    }
}

fn social_send(sim: &mut Sim, id: i64, message: &SocialUpdate<'_>) {
    let Some(session) = sim.session_for_character(id) else {
        return;
    };
    if session.expires != 0 || session.transferring {
        return;
    }
    let conn = session.conn;
    let sequence = session.ack;
    sim.send(conn, sequence, message);
}

/// System chat notice. Java's `notice` only checks the expiry, so a
/// transferring session can still receive it.
pub(crate) fn notice(sim: &mut Sim, id: i64, text: &str) {
    let Some(session) = sim.session_for_character(id).cloned() else {
        return;
    };
    if session.expires != 0 {
        return;
    }
    let message = ChatMessage::Notice {
        text: text.to_string(),
    };
    sim.send(session.conn, session.ack, &message);
}

fn party_names(sim: &Sim, party: Option<u64>) -> Vec<String> {
    let Some(party) = party else {
        return Vec::new();
    };
    sim.social
        .parties
        .get(&party)
        .map(|members| members.iter().map(|id| hero_name(sim, *id)).collect())
        .unwrap_or_default()
}

pub(crate) fn roster_update(sim: &Sim, id: i64) -> SocialUpdate<'static> {
    SocialUpdate::Party {
        members: party_names(sim, party_of(sim, id)),
    }
}

pub(crate) fn send_roster(sim: &mut Sim, id: i64) {
    let message = roster_update(sim, id);
    social_send(sim, id, &message);
}

fn save_trade(sim: &mut Sim, trade: &Trade) {
    sim.social.trades.insert(trade.a, trade.clone());
    sim.social.trades.insert(trade.b, trade.clone());
}

fn update_trade(sim: &mut Sim, trade: &Trade) {
    for id in [trade.a, trade.b] {
        let peer = trade.other(id);
        let mine = &trade.offers[&id];
        let theirs = &trade.offers[&peer];
        let message = SocialUpdate::Trade {
            id: peer,
            name: hero_name(sim, peer),
            version: trade.version,
            mine,
            theirs,
            ready: trade.agreed.contains(&id),
            peer_ready: trade.agreed.contains(&peer),
        };
        social_send(sim, id, &message);
    }
}

fn cancel_trade(sim: &mut Sim, trade: &Trade, message: &str) {
    sim.social.trades.remove(&trade.a);
    sim.social.trades.remove(&trade.b);
    let message = SocialUpdate::Closed {
        message: message.to_string(),
    };
    for id in [trade.a, trade.b] {
        social_send(sim, id, &message);
    }
}

fn leave_party(sim: &mut Sim, id: i64) {
    let Some(party) = party_of(sim, id) else {
        return;
    };
    let remaining = match sim.social.parties.get_mut(&party) {
        Some(members) => {
            members.retain(|member| *member != id);
            members.clone()
        }
        None => {
            set_party(sim, id, None);
            return;
        }
    };
    set_party(sim, id, None);
    if remaining.len() < 2 {
        sim.social.parties.remove(&party);
        for member in &remaining {
            set_party(sim, *member, None);
        }
    } else {
        sim.social.parties.insert(party, remaining.clone());
    }
    for member in remaining {
        send_roster(sim, member);
    }
}

fn invite(sim: &mut Sim, id: i64, request: &Request, tick: u64) -> Result<(), String> {
    let other = i64::from(request.id);
    require(
        available(sim, other)
            && other != id
            && sim
                .session_for_character(id)
                .zip(sim.session_for_character(other))
                .is_some_and(|(left, right)| left.region == right.region)
            && party_of(sim, other).is_none(),
        "Select an ungrouped player nearby.",
    )?;
    let full = party_of(sim, id).is_some_and(|party| {
        sim.social
            .parties
            .get(&party)
            .is_none_or(|members| members.len() >= PARTY_LIMIT)
    });
    require(!full, "Party full.")?;
    require(
        !sim.social.invites.contains_key(&other),
        "Invitation pending.",
    )?;
    sim.social.invites.insert(
        other,
        Invite {
            from: id,
            until: tick + INVITE_MS,
        },
    );
    let message = SocialUpdate::Invite {
        id,
        name: hero_name(sim, id),
    };
    social_send(sim, other, &message);
    notice(sim, id, "Party invitation sent.");
    Ok(())
}

fn answer_invite(
    sim: &mut Sim,
    id: i64,
    other: i64,
    accept: bool,
    tick: u64,
) -> Result<(), String> {
    let valid = sim
        .social
        .invites
        .get(&id)
        .is_some_and(|invite| invite.from == other && tick < invite.until);
    require(valid, "Invitation expired.")?;
    sim.social.invites.remove(&id);
    if !accept {
        notice(sim, other, "Party invitation declined.");
        return Ok(());
    }
    require(
        available(sim, other)
            && party_of(sim, id).is_none()
            && sim
                .session_for_character(id)
                .zip(sim.session_for_character(other))
                .is_some_and(|(left, right)| left.region == right.region),
        "Invitation unavailable.",
    )?;
    let (party, existing) = match party_of(sim, other) {
        Some(party) => (party, true),
        None => {
            sim.social.next_party += 1;
            (sim.social.next_party, false)
        }
    };
    let full = existing
        && sim
            .social
            .parties
            .get(&party)
            .is_none_or(|members| members.len() >= PARTY_LIMIT);
    require(!full, "Party full.")?;
    if !existing {
        sim.social.parties.insert(party, Vec::new());
    }
    let members = sim
        .social
        .parties
        .get_mut(&party)
        .expect("party was just created or already exists");
    if !members.contains(&other) {
        members.push(other);
    }
    if !members.contains(&id) {
        members.push(id);
    }
    let members = members.clone();
    set_party(sim, other, Some(party));
    set_party(sim, id, Some(party));
    for member in members {
        send_roster(sim, member);
    }
    Ok(())
}

fn trade_side(
    bag: &mut Bag,
    mine: Option<&Offer>,
    theirs: Option<&Offer>,
    id: i64,
    items: &crate::content::items::ItemCatalog,
) -> Result<TradeSide, String> {
    let mut instances = Vec::new();
    if let Some(mine) = mine {
        require(
            bag.rev == mine.revision && bag.gold >= mine.gold,
            "Offer changed.",
        )?;
        bag.gold -= mine.gold;
        for (slot, item) in &mine.items {
            let source = crate::game::models::inventory::take(&mut bag.slots, slot, item.count)?;
            require(source.quantity(item.count) == *item, "Item moved.")?;
            instances.extend(item.instance_id.clone());
        }
    }
    if let Some(theirs) = theirs {
        bag.gold = bag
            .gold
            .checked_add(theirs.gold)
            .ok_or_else(|| "Invalid gold amount.".to_string())?;
        for (_, item) in &theirs.items {
            bag.serial += 1;
            let received = BagItem {
                uid: bag.serial,
                key: item.key.clone(),
                tier: item.tier,
                count: item.count,
                definition: item.definition,
                instance_id: item.instance_id.clone(),
                crafted_by: item.crafted_by.clone(),
            };
            store_item(&mut bag.slots, received, BAG, items)?;
        }
    }
    let revision = bag.rev;
    bag.rev += 1;
    let snapshot = serde_json::to_string(bag).map_err(|error| error.to_string())?;
    require(
        snapshot.encode_utf16().count() <= 60_000,
        "Inventory too large.",
    )?;
    Ok(TradeSide {
        id,
        revision,
        snapshot,
        instances,
    })
}

fn settle(sim: &mut Sim, trade: &Trade) -> Vec<i64> {
    let Some(mut left) = sim.inventories.get(&trade.a).map(|item| item.bag.clone()) else {
        cancel_trade(
            sim,
            trade,
            "Trade cancelled. Check inventory space and offers.",
        );
        return Vec::new();
    };
    let Some(mut right) = sim.inventories.get(&trade.b).map(|item| item.bag.clone()) else {
        cancel_trade(
            sim,
            trade,
            "Trade cancelled. Check inventory space and offers.",
        );
        return Vec::new();
    };
    let a_side = trade_side(
        &mut left,
        trade.offers.get(&trade.a),
        trade.offers.get(&trade.b),
        trade.a,
        &sim.catalogs.items,
    );
    let b_side = trade_side(
        &mut right,
        trade.offers.get(&trade.b),
        trade.offers.get(&trade.a),
        trade.b,
        &sim.catalogs.items,
    );
    let (a_side, b_side) = match (a_side, b_side) {
        (Ok(a), Ok(b)) => (a, b),
        _ => {
            cancel_trade(
                sim,
                trade,
                "Trade cancelled. Check inventory space and offers.",
            );
            return Vec::new();
        }
    };
    if let Err(error) = sim.store.exchange(&a_side, &b_side) {
        eprintln!("[social] exchanging inventories: {error:#}");
        cancel_trade(
            sim,
            trade,
            "Trade cancelled. Check inventory space and offers.",
        );
        return Vec::new();
    }
    if let Some(inventory) = sim.inventories.get_mut(&trade.a) {
        inventory.bag = left;
    }
    if let Some(inventory) = sim.inventories.get_mut(&trade.b) {
        inventory.bag = right;
    }
    cancel_trade(sim, trade, "Trade complete.");
    vec![trade.a, trade.b]
}

fn inspect(sim: &mut Sim, id: i64, request: &Request) -> Result<(), String> {
    let target = if request.id < 0 {
        i64::from(request.id).unsigned_abs() as i64
    } else if request.id > 0 {
        i64::from(request.id)
    } else {
        0
    };
    require(inspectable(sim, id, target), "Target unavailable.")?;
    let Some(actor) = sim.combat.actor(target).cloned() else {
        return Err("Target unavailable.".to_string());
    };
    let kind_matches = if request.id < 0 {
        actor.is_hero()
    } else {
        actor.is_monster()
    };
    require(kind_matches, "Target unavailable.")?;
    let mut stats: BTreeMap<String, i64> = BTreeMap::new();
    stats.insert("health".to_string(), i64::from(actor.hp));
    stats.insert("maximum_health".to_string(), i64::from(actor.max_hp()));
    let message = if actor.is_hero() {
        if let Some(hero) = sim.heroes.get(&target) {
            for (key, value) in &hero.stats {
                stats.insert(key.clone(), i64::from(*value));
            }
        }
        stats.insert("attack_power".to_string(), i64::from(actor.attack_power()));
        stats.insert("skill_power".to_string(), i64::from(actor.skill_power()));
        stats.insert("defense".to_string(), i64::from(actor.defense()));
        let gear = sim
            .heroes
            .get(&target)
            .map(|hero| hero.worn.clone())
            .unwrap_or_default();
        SocialUpdate::Inspect {
            player: Some(target),
            name: hero_name(sim, target),
            stats,
            gear,
        }
    } else {
        stats.insert(
            "attack_power".to_string(),
            i64::from(actor.stats.get_base(Stat::AttackPower)),
        );
        stats.insert(
            "defense".to_string(),
            i64::from(actor.stats.get_base(Stat::Defense)),
        );
        stats.insert(
            "skill_power".to_string(),
            i64::from(actor.stats.get_base(Stat::SkillPower)),
        );
        stats.insert(
            "combat_speed_percent".to_string(),
            i64::from(actor.stats.get_base(Stat::CombatSpeed)),
        );
        let species = actor.species().unwrap_or("").to_string();
        SocialUpdate::Inspect {
            player: None,
            name: species,
            stats,
            gear: BTreeMap::<String, BagItem>::new(),
        }
    };
    social_send(sim, id, &message);
    Ok(())
}

fn open_trade(sim: &mut Sim, id: i64, other: i64, tick: u64) -> Result<Vec<i64>, String> {
    sim.social.serial += 1;
    let mut offers = HashMap::new();
    for who in [id, other] {
        let inventory = sim.inventories.get(&who).ok_or("Inventory unavailable.")?;
        offers.insert(
            who,
            Offer {
                edited: sim.social.serial,
                revision: inventory.bag.rev,
                ..Offer::default()
            },
        );
    }
    let trade = Trade {
        a: id,
        b: other,
        version: sim.social.serial,
        until: tick + TRADE_MS,
        offers,
        agreed: HashSet::new(),
    };
    save_trade(sim, &trade);
    update_trade(sim, &trade);
    Ok(Vec::new())
}

fn request_inner(sim: &mut Sim, id: i64, request: Request, tick: u64) -> Result<Vec<i64>, String> {
    let Some(action) = request.action.as_deref() else {
        return Err("Action unavailable.".to_string());
    };
    let other = i64::from(request.id);
    match action {
        "inspect" => {
            inspect(sim, id, &request)?;
            Ok(Vec::new())
        }
        "invite" => {
            invite(sim, id, &request, tick)?;
            Ok(Vec::new())
        }
        "accept" => {
            answer_invite(sim, id, other, true, tick)?;
            Ok(Vec::new())
        }
        "decline" => {
            answer_invite(sim, id, other, false, tick)?;
            Ok(Vec::new())
        }
        "leave" => {
            leave_party(sim, id);
            send_roster(sim, id);
            Ok(Vec::new())
        }
        "trade" => {
            require(
                near(sim, id, other, tick as i64),
                "Stand within 6 m, outside combat.",
            )?;
            require(
                !sim.social.trades.contains_key(&id) && !sim.social.trades.contains_key(&other),
                "Already trading.",
            )?;
            // The window opens once both sides asked; accepting is asking back.
            if sim
                .social
                .asks
                .get(&id)
                .is_some_and(|ask| ask.from == other && tick < ask.until)
            {
                sim.social.asks.remove(&id);
                sim.social.asks.remove(&other);
                return open_trade(sim, other, id, tick);
            }
            require(
                !sim.social.asks.contains_key(&other),
                "They already have a trade request waiting.",
            )?;
            sim.social.asks.insert(
                other,
                Invite {
                    from: id,
                    until: tick + INVITE_MS,
                },
            );
            let message = SocialUpdate::TradeAsk {
                id,
                name: hero_name(sim, id),
            };
            social_send(sim, other, &message);
            let text = format!("Trade request sent to {}.", hero_name(sim, other));
            notice(sim, id, &text);
            Ok(Vec::new())
        }
        "cancel"
            if !sim.social.trades.contains_key(&id)
                && sim
                    .social
                    .asks
                    .get(&id)
                    .is_some_and(|ask| ask.from == other) =>
        {
            sim.social.asks.remove(&id);
            let text = format!("{} declined your trade request.", hero_name(sim, id));
            notice(sim, other, &text);
            Ok(Vec::new())
        }
        "offer" | "confirm" | "exchange" | "cancel" => {
            let Some(mut trade) = sim.social.trades.get(&id).cloned() else {
                return Err("Trade closed.".to_string());
            };
            require(trade.other(id) == other, "Trade closed.")?;
            if action == "cancel" {
                cancel_trade(sim, &trade, "Trade cancelled.");
                return Ok(Vec::new());
            }
            // Editing or locking an offer only concerns its owner, so the other
            // side may have moved on. Settlement requires the exact pair of
            // offers shown to the sender.
            require(
                trade.version == request.version
                    || (action != "exchange"
                        && (trade.offers[&id].edited..trade.version).contains(&request.version)),
                "Offer changed. Review it again.",
            )?;
            if !near(sim, id, other, tick as i64) || tick >= trade.until {
                cancel_trade(sim, &trade, "Trade unavailable.");
                return Ok(Vec::new());
            }
            if action == "exchange" {
                require(
                    trade.offers.values().all(|offer| offer.frozen),
                    "Both players must confirm first.",
                )?;
                trade.agreed.insert(id);
                if trade.agreed.len() == 2 {
                    return Ok(settle(sim, &trade));
                }
            } else {
                require(!trade.offers[&id].frozen, "Your offer is locked.")?;
                if action == "offer" {
                    let bag = &sim.inventories.get(&id).ok_or("Offer changed.")?.bag;
                    require(
                        (0..=bag.gold).contains(&request.gold),
                        "Invalid gold amount.",
                    )?;
                    let offer = trade.offers.get_mut(&id).unwrap();
                    require(offer.revision == bag.rev, "Inventory changed.")?;
                    if let Some(slot) = request.slot.as_ref().filter(|s| !s.is_empty()) {
                        let mut item = bag
                            .slots
                            .get(slot)
                            .filter(|entry| {
                                numbered(slot, BAG)
                                    && entry.uid == request.uid
                            })
                            .cloned()
                            .ok_or("Invalid item.")?;
                        require(
                            !sim.catalogs.items.rules(&item.key).no_trade,
                            "This item cannot be traded.",
                        )?;
                        let count = request.count.unwrap_or(item.count);
                        require(
                            (0..=item.count).contains(&count)
                                && (count == 0
                                    || count == item.count
                                    || item.instance_id.is_none()),
                            "Invalid quantity.",
                        )?;
                        offer.items.retain(|(key, _)| key != slot);
                        if count > 0 {
                            require(offer.items.len() < OFFER_LIMIT, "Offer full.")?;
                            item.count = count;
                            offer.items.push((slot.clone(), item));
                        }
                    }
                    offer.gold = request.gold;
                    offer.edited = sim.social.serial + 1;
                } else {
                    require(
                        trade
                            .offers
                            .values()
                            .any(|o| o.gold > 0 || !o.items.is_empty()),
                        "Offer an item or gold first.",
                    )?;
                    // Lock only this side, without debiting the durable bag.
                    let offer = trade.offers.get_mut(&id).unwrap();
                    require(
                        sim.inventories
                            .get(&id)
                            .is_some_and(|v| v.bag.rev == offer.revision),
                        "Inventory changed.",
                    )?;
                    offer.frozen = true;
                }
                sim.social.serial += 1;
                trade.version = sim.social.serial;
                trade.until = tick + TRADE_MS;
            }
            save_trade(sim, &trade);
            update_trade(sim, &trade);
            Ok(Vec::new())
        }
        _ => Err("Unknown social action.".to_string()),
    }
}

/// Handle one `SOCIAL_REQUEST` body. Returns character ids whose bags changed
/// and therefore need a quest inventory touch.
pub(crate) fn request(sim: &mut Sim, id: i64, payload: &[u8], tick: u64) -> Vec<i64> {
    let parsed = parse_request(payload);
    let result = match parsed {
        Err(()) => Err("Invalid request.".to_string()),
        Ok(None) => Err("Action unavailable.".to_string()),
        Ok(Some(request)) => {
            if request.action.is_none() || !available(sim, id) {
                Err("Action unavailable.".to_string())
            } else {
                request_inner(sim, id, request, tick)
            }
        }
    };
    match result {
        Ok(touched) => touched,
        Err(message) => {
            if let Some(trade) = sim.social.trades.get(&id).cloned() {
                update_trade(sim, &trade);
            }
            notice(sim, id, &message);
            Vec::new()
        }
    }
}

/// Java `Social.tick`: expire invitations, then cancel trades whose deadline
/// passed or whose pair no longer stands near each other out of combat.
pub(crate) fn tick(sim: &mut Sim, tick: u64) {
    sim.social.invites.retain(|_, invite| tick < invite.until);
    sim.social.asks.retain(|_, ask| tick < ask.until);
    let mut seen = HashSet::new();
    let trades: Vec<Trade> = sim
        .social
        .trades
        .values()
        .filter(|trade| seen.insert(trade.version))
        .cloned()
        .collect();
    for trade in trades {
        if trade.offers.iter().any(|(id, o)| {
            sim.inventories
                .get(id)
                .is_none_or(|v| v.bag.rev != o.revision)
        }) {
            cancel_trade(sim, &trade, "Inventory changed. Trade cancelled.");
        } else if tick >= trade.until || !near(sim, trade.a, trade.b, tick as i64) {
            cancel_trade(sim, &trade, "Trade expired or interrupted.");
        }
    }
}

/// Remove every social reference held by a retiring session. Java leaves the
/// party, drops both directions of pending invitations, and cancels the trade.
pub(crate) fn retire(sim: &mut Sim, id: i64) {
    leave_party(sim, id);
    sim.social.invites.remove(&id);
    sim.social.invites.retain(|_, invite| invite.from != id);
    sim.social.asks.remove(&id);
    sim.social.asks.retain(|_, ask| ask.from != id);
    if let Some(trade) = sim.social.trades.get(&id).cloned() {
        cancel_trade(sim, &trade, "Trade cancelled.");
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use std::path::Path;
    use std::sync::Arc;

    use rusqlite::params;
    use serde_json::{Value, json};
    use tokio::sync::mpsc::{UnboundedReceiver, unbounded_channel};

    use super::*;
    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::events::engine::Engine;
    use crate::events::handlers::dispatch;
    use crate::events::handlers::session;
    use crate::events::metrics::Metrics;
    use crate::events::{Event, QuestEvent, SessionEvent, TickEvent};
    use crate::game::combat::state::Combatant;
    use crate::game::models::inventory::{Bag, Inventory};
    use crate::game::models::nav::Point;
    use crate::game::models::session::Session;
    use crate::game::services::world::World;
    use crate::ids::ConnId;
    use crate::protocol::from_client_packet;
    use crate::protocol::net::{ConnectionRegistry, Outbound};
    use crate::protocol::requests;
    use crate::protocol::{MessageType, Packet};
    use crate::sim::state::SimServices;
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    pub(crate) struct Fixture {
        pub(crate) sim: Sim,
        registry: Arc<ConnectionRegistry>,
        _directory: tempfile::TempDir,
    }

    pub(crate) fn fixture() -> Fixture {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("social.sqlite");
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
        let sim = Sim::new(
            config,
            registry.clone(),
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
        Fixture {
            sim,
            registry,
            _directory: directory,
        }
    }

    pub(crate) fn player(
        fixture: &mut Fixture,
        conn: u64,
        id: i64,
        name: &str,
        bag: Bag,
    ) -> UnboundedReceiver<Outbound> {
        let conn = ConnId(conn);
        let (out, input) = unbounded_channel();
        fixture.registry.register(conn, out);
        let snapshot = serde_json::to_string(&bag).unwrap();
        {
            let connection = fixture.sim.store.connect().unwrap();
            connection
                .execute(
                    "INSERT OR IGNORE INTO accounts(id,username,password) VALUES(?1,?2,'')",
                    params![id, name],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT OR IGNORE INTO characters(id,account_id,name,region,look) VALUES(?1,?1,?2,'town',0)",
                    params![id, name],
                )
                .unwrap();
        }
        fixture.sim.store.inventory(id, &snapshot).unwrap();
        fixture
            .sim
            .inventories
            .insert(id, Inventory::new(id, bag.clone()));
        let mut actor = Combatant::new_hero(id, name, Some(Point::new(0, 0, 0)));
        actor.region = Some("town".to_string());
        fixture.sim.combat.insert_actor(actor);
        fixture.sim.sessions.insert(
            conn,
            Session::new(
                conn,
                id,
                name.to_string(),
                id,
                name.to_string(),
                "town".to_string(),
                0,
            ),
        );
        input
    }

    fn place(sim: &mut Sim, id: i64, x: i32) {
        sim.combat.actor_mut(id).unwrap().point = Some(Point::new(x, 0, 0));
    }

    /// Character 1 asks, character 2 accepts.
    fn start_trade(sim: &mut Sim, tick: u64) {
        for (id, other) in [(1, 2), (2, 1)] {
            let body = requests::encode::social("trade", other, None, 0, 0, 0);
            assert!(request(sim, id, &body, tick).is_empty());
        }
    }

    pub(crate) fn drain(input: &mut UnboundedReceiver<Outbound>) -> Vec<Packet> {
        let mut packets = Vec::new();
        while let Ok(outbound) = input.try_recv() {
            if let Outbound::Message { .. } = &outbound {
                packets.push(outbound.into_packet());
            }
        }
        packets
    }

    fn bodies(packets: &[Packet], kind: MessageType) -> Vec<Value> {
        packets
            .iter()
            .filter(|packet| packet.message_type == kind)
            .map(|packet| match kind {
                MessageType::SocialUpdate => {
                    crate::protocol::messages::test_decode::social_update(&packet.payload)
                }
                MessageType::ChatMessage => {
                    crate::protocol::messages::test_decode::chat_message(&packet.payload)
                }
                kind => panic!("unexpected message {kind:?}"),
            })
            .map(|body| body.unwrap())
            .collect()
    }

    fn last_social(input: &mut UnboundedReceiver<Outbound>) -> Value {
        let packets = drain(input);
        bodies(&packets, MessageType::SocialUpdate)
            .pop()
            .expect("social update")
    }

    fn last_notice(input: &mut UnboundedReceiver<Outbound>) -> String {
        let packets = drain(input);
        let bodies = bodies(&packets, MessageType::ChatMessage);
        let body = bodies.last().expect("chat notice");
        assert_eq!(body["channel"], "system");
        body["text"].as_str().unwrap().to_string()
    }

    fn last_social_and_notice(input: &mut UnboundedReceiver<Outbound>) -> (Value, String) {
        let packets = drain(input);
        let social = bodies(&packets, MessageType::SocialUpdate)
            .pop()
            .expect("social update");
        let chats = bodies(&packets, MessageType::ChatMessage);
        let notice = chats.last().expect("chat notice");
        assert_eq!(notice["channel"], "system");
        (social, notice["text"].as_str().unwrap().to_string())
    }

    #[test]
    fn party_invite_accept_and_leave_send_rosters() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("invite", 2, None, 0, 0, 0),
                0
            )
            .is_empty()
        );
        assert_eq!(
            last_social(&mut b),
            json!({"type":"invite","id":1,"name":"Alpha"})
        );
        assert_eq!(last_notice(&mut a), "Party invitation sent.");
        assert!(drain(&mut a).is_empty());

        assert!(
            request(
                &mut fixture.sim,
                2,
                &requests::encode::social("accept", 1, None, 0, 0, 0),
                1
            )
            .is_empty()
        );
        let roster = json!({"type":"party","members":["Alpha","Beta"]});
        assert_eq!(last_social(&mut a), roster);
        assert_eq!(last_social(&mut b), roster);
        assert_eq!(party_of(&fixture.sim, 1), party_of(&fixture.sim, 2));
        assert!(party_of(&fixture.sim, 1).is_some());

        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("leave", 0, None, 0, 0, 0),
                2
            )
            .is_empty()
        );
        let empty = json!({"type":"party","members":[]});
        assert_eq!(last_social(&mut a), empty);
        assert_eq!(last_social(&mut b), empty);
        assert_eq!(party_of(&fixture.sim, 1), None);
        assert_eq!(party_of(&fixture.sim, 2), None);
        assert!(fixture.sim.social.parties.is_empty());
    }

    #[test]
    fn party_requests_report_exact_errors_and_decline_notice() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            0,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);

        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            1,
        );
        assert_eq!(last_notice(&mut a), "Invitation pending.");

        assert!(
            request(
                &mut fixture.sim,
                2,
                &requests::encode::social("decline", 1, None, 0, 0, 0),
                2
            )
            .is_empty()
        );
        assert_eq!(last_notice(&mut a), "Party invitation declined.");
        assert!(drain(&mut b).is_empty());

        request(
            &mut fixture.sim,
            2,
            &requests::encode::social("accept", 1, None, 0, 0, 0),
            3,
        );
        assert_eq!(last_notice(&mut b), "Invitation expired.");

        fixture.sim.sessions.get_mut(&ConnId(12)).unwrap().region = "wetlands".to_string();
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            4,
        );
        assert_eq!(last_notice(&mut a), "Select an ungrouped player nearby.");

        assert_eq!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("inspect", 0, None, 0, 0, 0),
                5
            ),
            Vec::<i64>::new()
        );
        assert_eq!(last_notice(&mut a), "Target unavailable.");
    }

    #[test]
    fn trade_offers_settle_and_return_both_quest_touches() {
        let mut fixture = fixture();
        let mut bag_a = Bag::default();
        bag_a.gold = 100;
        let sword = bag_a
            .mint("arming_sword", 1, 1, &fixture.sim.catalogs.items)
            .unwrap();
        bag_a.slots.insert("0".to_string(), sword);
        let mut bag_b = Bag::default();
        bag_b.gold = 50;
        let mut a = player(&mut fixture, 11, 1, "Alpha", bag_a);
        let mut b = player(&mut fixture, 12, 2, "Beta", bag_b);
        place(&mut fixture.sim, 2, 1000);

        start_trade(&mut fixture.sim, 10);
        let update = last_social(&mut a);
        assert_eq!(update["type"], "trade");
        assert_eq!(update["id"], 2);
        assert_eq!(update["name"], "Beta");
        assert_eq!(update["version"], 1);
        assert_eq!(
            update["mine"],
            json!({"items":[],"gold":0,"revision":0,"frozen":false,"edited":1})
        );
        assert_eq!(update["theirs"], update["mine"]);
        assert_eq!(update["ready"], false);
        assert_eq!(update["peerReady"], false);
        let other_update = last_social(&mut b);
        assert_eq!(other_update["id"], 1);
        assert_eq!(other_update["name"], "Alpha");

        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("offer", 2, Some("0"), 1, 30, 1),
                11
            )
            .is_empty()
        );
        let update = last_social(&mut a);
        assert_eq!(update["version"], 2);
        assert_eq!(update["mine"]["items"][0]["slot"], "0");
        assert_eq!(update["mine"]["items"][0]["item"]["key"], "arming_sword");
        assert_eq!(update["mine"]["gold"], 30);
        assert_eq!(update["mine"]["revision"], 0);
        let _ = last_social(&mut b);

        assert!(
            request(
                &mut fixture.sim,
                2,
                &requests::encode::social("offer", 1, None, 0, 10, 2),
                12
            )
            .is_empty()
        );
        let update = last_social(&mut a);
        assert_eq!(update["version"], 3);
        assert_eq!(update["theirs"]["gold"], 10);
        assert_eq!(update["theirs"].get("item"), None);
        let _ = last_social(&mut b);

        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("confirm", 2, None, 0, 0, 3),
                13
            )
            .is_empty()
        );
        let update = last_social(&mut b);
        assert_eq!(update["ready"], false);
        assert_eq!(update["theirs"]["frozen"], true);
        assert_eq!(update["mine"]["frozen"], false);
        assert_eq!(update["peerReady"], false);
        assert!(reserved(&fixture.sim, 1) && !reserved(&fixture.sim, 2));
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("offer", 2, None, 0, 0, 4),
            14,
        );
        assert_eq!(last_notice(&mut a), "Your offer is locked.");
        for (id, other) in [(1, 2), (2, 1)] {
            request(
                &mut fixture.sim,
                id,
                &requests::encode::social("exchange", other, None, 0, 0, 4),
                14,
            );
        }
        assert_eq!(last_notice(&mut a), "Both players must confirm first.");
        assert_eq!(last_notice(&mut b), "Both players must confirm first.");
        // An older version still locks: only this side's offer matters.
        request(
            &mut fixture.sim,
            2,
            &requests::encode::social("confirm", 1, None, 0, 0, 3),
            14,
        );
        assert_eq!(last_social(&mut a)["theirs"]["frozen"], true);
        assert!(reserved(&fixture.sim, 1) && reserved(&fixture.sim, 2));
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("exchange", 2, None, 0, 0, 5),
            15,
        );
        assert_eq!(last_social(&mut b)["peerReady"], true);
        let _ = last_social(&mut a);

        let events = session::handle(
            &mut fixture.sim,
            SessionEvent::SocialRequested {
                conn: ConnId(12),
                sequence: 99,
                payload: requests::encode::social("exchange", 1, None, 0, 0, 5),
            },
        )
        .unwrap();
        assert_eq!(events.len(), 2);
        assert!(matches!(
            &events[0],
            Event::Quest(QuestEvent::TouchInventory { id: 1 })
        ));
        assert!(matches!(
            &events[1],
            Event::Quest(QuestEvent::TouchInventory { id: 2 })
        ));
        assert_eq!(fixture.sim.sessions[&ConnId(12)].ack, 99);

        assert_eq!(
            last_social(&mut a),
            json!({"type":"closed","message":"Trade complete."})
        );
        assert_eq!(
            last_social(&mut b),
            json!({"type":"closed","message":"Trade complete."})
        );
        let left = &fixture.sim.inventories[&1].bag;
        assert_eq!(left.gold, 80);
        assert_eq!(left.rev, 1);
        assert!(!left.slots.contains_key("0"));
        let right = &fixture.sim.inventories[&2].bag;
        assert_eq!(right.gold, 70);
        assert_eq!(right.rev, 1);
        assert_eq!(right.serial, 1);
        let received = right
            .slots
            .values()
            .find(|item| item.key == "arming_sword")
            .unwrap();
        assert_eq!(received.uid, 1);
        assert!(fixture.sim.social.trades.is_empty());
    }

    #[test]
    fn partial_stack_and_gold_survive_cancel_then_settle_once() {
        let mut f = fixture();
        let mut bag = Bag::default();
        bag.gold = 12;
        let logs = bag.mint("wood_log", 1, 10, &f.sim.catalogs.items).unwrap();
        let uid = logs.uid;
        bag.slots.insert("0".into(), logs);
        let mut a = player(&mut f, 11, 1, "Alpha", bag);
        let _b = player(&mut f, 12, 2, "Beta", Bag::default());
        place(&mut f.sim, 2, 1000);
        let sim = &mut f.sim;
        for cancel in [true, false] {
            start_trade(sim, 0);
            let version = sim.social.serial;
            let offer = |n: i32| {
                let mut body = requests::encode::social("offer", 2, Some("0"), uid, 7, version);
                body.extend(n.to_be_bytes());
                body
            };
            request(sim, 1, &offer(11), 1);
            assert_eq!(last_notice(&mut a), "Invalid quantity.");
            request(sim, 1, &offer(4), 2);
            for (id, other, seen) in [(2, 1, version), (1, 2, version + 2)] {
                assert!(!reserved(sim, id));
                request(
                    sim,
                    id,
                    &requests::encode::social("confirm", other, None, 0, 0, seen),
                    4,
                );
                assert!(reserved(sim, id));
            }
            request(
                sim,
                1,
                &requests::encode::social("exchange", 2, None, 0, 0, version + 3),
                5,
            );
            let last = requests::encode::social(
                if cancel { "cancel" } else { "exchange" },
                1,
                None,
                0,
                0,
                version + 3,
            );
            request(sim, 2, &last, 6);
            request(sim, 2, &last, 7);
            assert!(!reserved(sim, 1));
            let left = &sim.inventories[&1].bag;
            let right = &sim.inventories[&2].bag;
            assert_eq!(left.slots["0"].count, if cancel { 10 } else { 6 });
            assert_eq!(left.gold, if cancel { 12 } else { 5 });
            assert_eq!(right.gold + left.gold, 12);
            assert_eq!(
                right.slots.values().map(|i| i.count).sum::<i32>(),
                if cancel { 0 } else { 4 }
            );
        }
    }

    #[test]
    fn trade_opens_only_after_the_other_player_accepts() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        let sim = &mut fixture.sim;
        let ask = |other| requests::encode::social("trade", other, None, 0, 0, 0);

        request(sim, 1, &ask(2), 0);
        assert!(sim.social.trades.is_empty());
        assert_eq!(last_notice(&mut a), "Trade request sent to Beta.");
        assert_eq!(
            last_social(&mut b),
            json!({"type":"trade_ask","id":1,"name":"Alpha"})
        );
        request(sim, 1, &ask(2), 1);
        assert_eq!(
            last_notice(&mut a),
            "They already have a trade request waiting."
        );
        assert!(sim.social.trades.is_empty() && drain(&mut b).is_empty());

        request(
            sim,
            2,
            &requests::encode::social("cancel", 1, None, 0, 0, 0),
            2,
        );
        assert_eq!(last_notice(&mut a), "Beta declined your trade request.");
        assert!(sim.social.asks.is_empty() && sim.social.trades.is_empty());

        // An expired request can no longer be accepted.
        request(sim, 1, &ask(2), 3);
        tick(sim, 3 + INVITE_MS);
        assert!(sim.social.asks.is_empty());

        start_trade(sim, 4000);
        assert!(sim.social.asks.is_empty());
        assert_eq!(last_social(&mut a)["type"], "trade");
        assert_eq!(last_social(&mut b)["type"], "trade");
        retire(sim, 2);
        assert!(sim.social.trades.is_empty());
        request(sim, 1, &ask(2), 4001);
        retire(sim, 1);
        assert!(sim.social.asks.is_empty());
    }

    #[test]
    fn wings_can_be_offered_but_untradeable_items_cannot() {
        let mut fixture = fixture();
        let mut bag = Bag::default();
        for (slot, key, tier) in [("0", "relic_kharoz", 6), ("1", "venom_extractor", 1)] {
            let item = bag
                .mint(key, tier, 1, &fixture.sim.catalogs.items)
                .unwrap();
            bag.slots.insert(slot.to_string(), item);
        }
        let mut a = player(&mut fixture, 11, 1, "Alpha", bag);
        let _b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        start_trade(&mut fixture.sim, 0);
        let _ = last_social(&mut a);
        let refused = requests::encode::social("offer", 2, Some("1"), 2, 0, 1);
        request(&mut fixture.sim, 1, &refused, 1);
        let (update, notice) = last_social_and_notice(&mut a);
        assert_eq!(notice, "This item cannot be traded.");
        assert_eq!(update["mine"]["items"], json!([]));
        let wings = requests::encode::social("offer", 2, Some("0"), 1, 0, 1);
        request(&mut fixture.sim, 1, &wings, 2);
        let update = last_social(&mut a);
        assert_eq!(update["mine"]["items"][0]["item"]["key"], "relic_kharoz");
    }

    #[test]
    fn trade_errors_keep_offers_and_cancel_closes_both() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);

        start_trade(&mut fixture.sim, 0);
        let _ = last_social(&mut a);
        let _ = last_social(&mut b);

        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("offer", 2, None, 0, 1, 1),
            1,
        );
        let (update, notice) = last_social_and_notice(&mut a);
        assert_eq!(update["type"], "trade");
        assert_eq!(notice, "Invalid gold amount.");
        let _ = last_social(&mut b);

        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("offer", 2, Some("0"), 1, 0, 1),
            2,
        );
        let (update, notice) = last_social_and_notice(&mut a);
        assert_eq!(update["type"], "trade");
        assert_eq!(notice, "Invalid item.");
        let _ = last_social(&mut b);

        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("offer", 2, None, 0, 0, 0),
            3,
        );
        let (update, notice) = last_social_and_notice(&mut a);
        assert_eq!(update["type"], "trade");
        assert_eq!(notice, "Offer changed. Review it again.");
        let _ = last_social(&mut b);

        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("confirm", 2, None, 0, 0, 1),
            4,
        );
        let (update, notice) = last_social_and_notice(&mut a);
        assert_eq!(update["type"], "trade");
        assert_eq!(notice, "Offer an item or gold first.");
        let _ = last_social(&mut b);

        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("cancel", 2, None, 0, 0, 999),
                5
            )
            .is_empty()
        );
        assert_eq!(
            last_social(&mut a),
            json!({"type":"closed","message":"Trade cancelled."})
        );
        assert_eq!(
            last_social(&mut b),
            json!({"type":"closed","message":"Trade cancelled."})
        );
        assert!(fixture.sim.social.trades.is_empty());
    }

    #[test]
    fn social_tick_expires_invites_silently_and_cancels_broken_trades() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            0,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        tick(&mut fixture.sim, 3000);
        assert!(fixture.sim.social.invites.is_empty());
        assert!(drain(&mut b).is_empty());

        start_trade(&mut fixture.sim, 3000);
        let _ = last_social(&mut a);
        let _ = last_social(&mut b);
        fixture.sim.combat.actor_mut(2).unwrap().opponent = Some(999);
        tick(&mut fixture.sim, 3001);
        assert_eq!(
            last_social(&mut a),
            json!({"type":"closed","message":"Trade expired or interrupted."})
        );
        assert_eq!(
            last_social(&mut b),
            json!({"type":"closed","message":"Trade expired or interrupted."})
        );
        assert!(fixture.sim.social.trades.is_empty());
    }

    #[test]
    fn retire_cleans_party_invites_and_trade() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        let mut c = player(&mut fixture, 13, 3, "Gamma", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        place(&mut fixture.sim, 3, 2000);
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            0,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        request(
            &mut fixture.sim,
            2,
            &requests::encode::social("accept", 1, None, 0, 0, 0),
            1,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 3, None, 0, 0, 0),
            2,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut c);
        request(
            &mut fixture.sim,
            3,
            &requests::encode::social("invite", 1, None, 0, 0, 0),
            2,
        );
        let _ = drain(&mut c);
        let _ = drain(&mut a);
        start_trade(&mut fixture.sim, 3);
        let _ = drain(&mut a);
        let _ = drain(&mut b);

        retire(&mut fixture.sim, 1);
        assert!(fixture.sim.social.parties.is_empty());
        assert!(fixture.sim.social.invites.is_empty());
        assert!(fixture.sim.social.trades.is_empty());
        assert_eq!(party_of(&fixture.sim, 2), None);
        let b_packets = drain(&mut b);
        let b_social = bodies(&b_packets, MessageType::SocialUpdate);
        assert_eq!(
            b_social.first(),
            Some(&json!({"type":"party","members":[]}))
        );
        assert_eq!(
            b_social.last(),
            Some(&json!({"type":"closed","message":"Trade cancelled."}))
        );
        assert!(drain(&mut c).is_empty());
        assert_eq!(
            last_social(&mut a),
            json!({"type":"closed","message":"Trade cancelled."})
        );
    }

    #[test]
    fn inspect_uses_signed_target_kind_and_sorted_maps() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let _ = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        let mut monster = Combatant::new_monster(
            100,
            "rat",
            "Rat",
            30,
            0.5,
            Some(Point::new(2000, 0, 0)),
            12,
            3,
            4,
            0,
        );
        monster.region = Some("town".to_string());
        fixture.sim.combat.insert_actor(monster);

        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("inspect", -2, None, 0, 0, 0),
                0
            )
            .is_empty()
        );
        let packets = drain(&mut a);
        let hero = bodies(&packets, MessageType::SocialUpdate).pop().unwrap();
        assert_eq!(hero["type"], "inspect");
        assert_eq!(hero["player"], 2);
        assert_eq!(hero["name"], "Beta");
        assert_eq!(hero["gear"], json!({}));
        assert_eq!(hero["stats"]["health"], 500);
        assert_eq!(hero["stats"]["maximum_health"], 500);
        assert_eq!(hero["stats"]["attack_power"], 10);
        assert_eq!(hero["stats"]["skill_power"], 10);
        assert_eq!(hero["stats"]["defense"], 10);
        let raw = &packets[0].payload;
        let position = |needle: &[u8]| {
            raw.windows(needle.len())
                .position(|window| window == needle)
                .unwrap()
        };
        let attack = position(b"attack_power");
        let defense = position(b"defense");
        let health = position(b"health");
        let maximum = position(b"maximum_health");
        let skill = position(b"skill_power");
        assert!(attack < defense && defense < health && health < maximum && maximum < skill);

        assert!(
            request(
                &mut fixture.sim,
                1,
                &requests::encode::social("inspect", 100, None, 0, 0, 0),
                1
            )
            .is_empty()
        );
        let monster = last_social(&mut a);
        assert_eq!(monster["type"], "inspect");
        assert_eq!(monster["name"], "rat");
        assert_eq!(monster.get("player"), None);
        assert_eq!(monster["gear"], json!({}));
        assert_eq!(monster["stats"]["health"], 30);
        assert_eq!(monster["stats"]["maximum_health"], 30);
        assert_eq!(monster["stats"]["attack_power"], 12);
        assert_eq!(monster["stats"]["defense"], 3);
        assert_eq!(monster["stats"]["skill_power"], 4);
        assert_eq!(monster["stats"]["combat_speed_percent"], 100);

        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("inspect", 2, None, 0, 0, 0),
            2,
        );
        assert_eq!(last_notice(&mut a), "Target unavailable.");
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("inspect", -100, None, 0, 0, 0),
            3,
        );
        assert_eq!(last_notice(&mut a), "Target unavailable.");
    }

    #[test]
    fn social_packet_is_acked_and_oversize_body_is_ignored() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());

        let event = from_client_packet(
            ConnId(11),
            Packet::new(
                41,
                MessageType::SocialRequest,
                requests::encode::social("inspect", 0, None, 0, 0, 0),
            )
            .unwrap(),
        );
        let Event::Session(SessionEvent::SocialRequested {
            conn,
            sequence,
            payload,
        }) = event
        else {
            panic!("social request did not map to its session event");
        };
        assert_eq!(conn, ConnId(11));
        assert_eq!(sequence, 41);
        assert_eq!(
            payload,
            requests::encode::social("inspect", 0, None, 0, 0, 0)
        );

        let events = session::handle(
            &mut fixture.sim,
            SessionEvent::SocialRequested {
                conn: ConnId(11),
                sequence: 42,
                payload: vec![255],
            },
        )
        .unwrap();
        assert!(events.is_empty());
        assert_eq!(fixture.sim.sessions[&ConnId(11)].ack, 42);
        assert_eq!(last_notice(&mut a), "Invalid request.");

        let events = session::handle(
            &mut fixture.sim,
            SessionEvent::SocialRequested {
                conn: ConnId(11),
                sequence: 43,
                payload: vec![b' '; 1025],
            },
        )
        .unwrap();
        assert!(events.is_empty());
        assert_eq!(fixture.sim.sessions[&ConnId(11)].ack, 43);
        assert!(drain(&mut a).is_empty());
    }
    #[test]
    fn top_level_tick_retires_expired_sessions_before_social_tick() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            0,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        request(
            &mut fixture.sim,
            2,
            &requests::encode::social("accept", 1, None, 0, 0, 0),
            1,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        start_trade(&mut fixture.sim, 2);
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        fixture.sim.sessions.get_mut(&ConnId(11)).unwrap().expires = 2;
        fixture.sim.tick = 1;

        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Tick(TickEvent::Tick { tick: 1 }));
        engine.drain(1, &mut |event| dispatch(&mut fixture.sim, event));

        assert!(!fixture.sim.sessions.contains_key(&ConnId(11)));
        assert!(fixture.sim.sessions.contains_key(&ConnId(12)));
        assert!(fixture.sim.social.parties.is_empty());
        assert!(fixture.sim.social.trades.is_empty());
        assert_eq!(party_of(&fixture.sim, 2), None);
        let packets = drain(&mut b);
        let social = bodies(&packets, MessageType::SocialUpdate);
        assert_eq!(social.first(), Some(&json!({"type":"party","members":[]})));
        assert_eq!(
            social.last(),
            Some(&json!({"type":"closed","message":"Trade cancelled."}))
        );
        assert!(fixture.sim.combat.actor(1).is_none());
    }

    #[test]
    fn party_chat_reaches_only_party_members() {
        let mut fixture = fixture();
        let mut a = player(&mut fixture, 11, 1, "Alpha", Bag::default());
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        let mut c = player(&mut fixture, 13, 3, "Gamma", Bag::default());
        place(&mut fixture.sim, 2, 1000);
        request(
            &mut fixture.sim,
            1,
            &requests::encode::social("invite", 2, None, 0, 0, 0),
            0,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        request(
            &mut fixture.sim,
            2,
            &requests::encode::social("accept", 1, None, 0, 0, 0),
            1,
        );
        let _ = drain(&mut a);
        let _ = drain(&mut b);
        let _ = drain(&mut c);

        session::handle(
            &mut fixture.sim,
            SessionEvent::ChatRequested {
                conn: ConnId(11),
                sequence: 7,
                payload: requests::encode::chat("party hello"),
            },
        )
        .unwrap();
        let a_messages = bodies(&drain(&mut a), MessageType::ChatMessage);
        let b_messages = bodies(&drain(&mut b), MessageType::ChatMessage);
        assert!(drain(&mut c).is_empty());
        assert_eq!(a_messages.len(), 1);
        assert_eq!(b_messages.len(), 1);
        assert_eq!(a_messages[0]["channel"], "party");
        assert_eq!(a_messages[0]["text"], "hello");
        assert_eq!(b_messages[0]["sender"], "Alpha");
    }
    #[test]
    fn request_parser_matches_wire_layout() {
        let request = parse_request(&requests::encode::social("inspect", 1, Some("0"), 2, 3, 4))
            .unwrap()
            .unwrap();
        assert_eq!(request.action.as_deref(), Some("inspect"));
        assert_eq!(request.id, 1);
        assert_eq!(request.slot.as_deref(), Some("0"));
        assert_eq!(request.uid, 2);
        assert_eq!(request.gold, 3);
        assert_eq!(request.version, 4);

        assert!(parse_request(&[255]).is_err());
        assert!(parse_request(&[]).unwrap().is_none());
        let mut trailing = requests::encode::social("leave", 0, None, 0, 0, 0);
        trailing.push(0);
        assert!(parse_request(&trailing).is_err());
    }
}
