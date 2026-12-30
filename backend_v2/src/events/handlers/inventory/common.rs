//! Shared load, commit, snapshot, and reply flow for inventory events.

use std::collections::BTreeMap;

use crate::content::items::Smuggler;
use crate::events::Event;
use crate::events::inventory::{InventoryEvent, InventoryRequest};
use crate::events::session::ClientReply;
use crate::game::models::inventory::{Bag, BagItem, Inventory, market_types, require};
use crate::protocol::messages::ground_update::GroundUpdate;
use crate::protocol::messages::inventory_update::InventoryUpdate;
use crate::protocol::messages::market_offers::{self, MarketOffers};
use crate::sim::state::Sim;
use crate::storage::market::Sale;

pub(crate) use crate::game::services::inventory::{at_market, commit, copy, load, nearby};

pub(super) struct OpOutcome {
    pub commit: bool,
    pub sale: Option<Sale>,
    pub audit_reason: Option<&'static str>,
    pub events: Vec<InventoryEvent>,
}

impl OpOutcome {
    pub fn committed() -> Self {
        Self {
            commit: true,
            sale: None,
            audit_reason: None,
            events: Vec::new(),
        }
    }

    pub fn no_commit() -> Self {
        Self {
            commit: false,
            ..Self::committed()
        }
    }

    pub fn audit_opt(mut self, reason: Option<&'static str>) -> Self {
        if reason.is_some() {
            self.audit_reason = reason;
        }
        self
    }

    pub fn sale(mut self, sale: Option<Sale>) -> Self {
        self.sale = sale;
        self
    }

    pub fn event(mut self, event: InventoryEvent) -> Self {
        self.events.push(event);
        self
    }
}

/// One validated bag mutation. The request handler owns the operation; this
/// struct carries the pre-operation snapshot the shared commit step needs.
pub(super) struct Prepared {
    request: InventoryRequest,
    action: &'static str,
    inventory: Inventory,
    pub bag: Bag,
    before: BTreeMap<String, BagItem>,
}

/// Load the bag, check revision and combat rules, and apply drop expiry.
/// Errors that belong to the player are answered immediately, so callers only
/// run the operation when this returns `Some`.
pub(super) fn prepare(
    sim: &mut Sim,
    request: InventoryRequest,
    action: &'static str,
) -> Result<Option<Prepared>, anyhow::Error> {
    let inventory = match load(sim, request.id) {
        Ok(inventory) => inventory,
        Err(message) => return Err(anyhow::Error::msg(message)),
    };
    let result = (|| -> Result<Prepared, String> {
        require(
            request.rev == Some(inventory.revision()),
            "Bag changed. Try again.",
        )?;
        if request.combat == 2
            && !matches!(
                action,
                "move" | "split" | "pickup" | "pickup_nearby" | "drop"
            )
        {
            return Err("Finish active combat before using equipment or services.".to_string());
        }
        let before = inventory.bag.equipment();
        let mut bag = inventory.bag.clone();
        bag.expire(sim.now_ms);
        Ok(Prepared {
            request,
            action,
            inventory,
            bag,
            before,
        })
    })();
    match result {
        Ok(prepared) => Ok(Some(prepared)),
        Err(message) => {
            if let Some(reply) = request.reply {
                respond_inventory(sim, request.id, reply, &message);
            }
            Ok(None)
        }
    }
}

/// Commit a prepared operation and emit its changed facts. An operation error
/// is returned to the requesting player and writes nothing.
pub(super) fn finish(
    sim: &mut Sim,
    mut prepared: Prepared,
    result: Result<OpOutcome, String>,
) -> Result<Vec<Event>, anyhow::Error> {
    let outcome = match result {
        Ok(outcome) => outcome,
        Err(message) => {
            if let Some(reply) = prepared.request.reply {
                respond_inventory(sim, prepared.request.id, reply, &message);
            }
            return Ok(Vec::new());
        }
    };
    if outcome.commit
        && let Err(message) = require(
            prepared.request.combat == 0 || prepared.bag.equipment() == prepared.before,
            "Cannot change gear in combat.",
        )
    {
        if let Some(reply) = prepared.request.reply {
            respond_inventory(sim, prepared.request.id, reply, &message);
        }
        return Ok(Vec::new());
    }
    let mut events = Vec::new();
    if outcome.commit {
        let audit = outcome.audit_reason.unwrap_or(prepared.action);
        if let Err(message) = commit(
            sim,
            &mut prepared.inventory,
            prepared.bag,
            audit,
            outcome.sale,
        ) {
            if let Some(reply) = prepared.request.reply {
                respond_inventory(sim, prepared.request.id, reply, &message);
            }
            return Ok(Vec::new());
        }
        let equipment_changed = prepared.inventory.bag.equipment() != prepared.before;
        events.push(Event::Inventory(InventoryEvent::Changed {
            id: prepared.request.id,
        }));
        if equipment_changed {
            events.push(Event::Inventory(InventoryEvent::EquipmentChanged {
                id: prepared.request.id,
            }));
        }
    }
    events.extend(outcome.events.into_iter().map(Event::Inventory));
    if let Some(reply) = prepared.request.reply {
        respond_inventory(sim, prepared.request.id, reply, "");
    }
    Ok(events)
}

pub(super) fn reject(
    sim: &mut Sim,
    request: InventoryRequest,
    message: &str,
) -> Result<Vec<Event>, anyhow::Error> {
    if let Some(reply) = request.reply {
        let _ = load(sim, request.id);
        respond_inventory(sim, request.id, reply, message);
    }
    Ok(Vec::new())
}

/// Send an inventory snapshot with Java's `inventory(session, message)` side
/// effects. The packet keeps the sequence of the request that caused it even
/// when a later packet has already advanced the session acknowledgement.
pub(crate) fn respond_inventory(sim: &mut Sim, id: i64, reply: ClientReply, message: &str) {
    let live = sim
        .sessions
        .get(&reply.conn)
        .is_none_or(|session| session.expires == 0);
    if live {
        send_snapshot(sim, id, reply, message);
    }
    let revision = sim
        .inventories
        .get(&id)
        .map(|inventory| inventory.revision())
        .unwrap_or(-1);
    let ids = sim
        .inventories
        .get(&id)
        .map(|inventory| crate::game::services::inventory::nearby(sim, id, &inventory.bag.drops));
    let Some(session) = sim.sessions.get_mut(&reply.conn) else {
        return;
    };
    if session.character_id != id {
        return;
    }
    session.bag_rev = revision;
    let send_ground = session.expires == 0;
    if let Some(ids) = ids {
        session.nearby = ids.clone();
        if send_ground {
            sim.send(reply.conn, reply.sequence, &GroundUpdate(ids));
        }
    }
}

/// Send the receipt packet Java builds after an auction transaction. The
/// actor's bag revision is deliberately left untouched so the next frame
/// sends the full inventory snapshot, matching Java `publish`.
pub(crate) fn respond_receipt(sim: &mut Sim, id: i64, reply: ClientReply, left: i32, paid: i64) {
    let live = sim
        .sessions
        .get(&reply.conn)
        .is_none_or(|session| session.expires == 0);
    if live && let Some(inventory) = sim.inventories.get(&id) {
        let message = InventoryUpdate::Receipt {
            bag: &inventory.bag,
            left,
            paid,
        };
        sim.send(reply.conn, reply.sequence, &message);
    }
    let ids = sim
        .inventories
        .get(&id)
        .map(|inventory| crate::game::services::inventory::nearby(sim, id, &inventory.bag.drops));
    let Some(session) = sim.sessions.get_mut(&reply.conn) else {
        return;
    };
    if session.character_id != id {
        return;
    }
    let send_ground = session.expires == 0;
    if let Some(ids) = ids {
        session.nearby = ids.clone();
        if send_ground {
            sim.send(reply.conn, reply.sequence, &GroundUpdate(ids));
        }
    }
}

/// The terms of a smuggler within reach.
pub(super) fn smuggler(sim: &Sim, id: i64, npc: i32) -> Option<Smuggler> {
    let key = sim.world.npc_in_reach(id, npc)?;
    sim.catalogs.items.smuggler(key).cloned()
}

/// Tell a player at the Black Market what it pays for every kind of gear.
pub(super) fn send_offers(sim: &Sim, id: i64, reply: Option<ClientReply>) {
    let Some(reply) = reply else { return };
    let build = sim
        .connections
        .get(&reply.conn)
        .map_or(0, |info| info.build);
    if build < market_offers::SINCE_BUILD || !at_market(sim, id) {
        return;
    }
    let offers = market_types(&sim.catalogs.items)
        .map_err(anyhow::Error::msg)
        .and_then(|types| sim.market.offers(types));
    match offers {
        Ok(offers) => {
            let message = MarketOffers {
                offers,
                include_wanted: build >= market_offers::WANTED_SINCE_BUILD,
            };
            sim.send(reply.conn, reply.sequence, &message);
        }
        Err(error) => eprintln!("[inventory] market offers for character {id}: {error:#}"),
    }
}

pub(crate) fn send_snapshot(sim: &Sim, id: i64, reply: ClientReply, message: &str) {
    let Some(inventory) = sim.inventories.get(&id) else {
        return;
    };
    let mut message = message.to_string();
    let mut quotes = None;
    if at_market(sim, id) {
        match inventory.market_slots(&sim.catalogs.items) {
            Ok(slots) if slots.is_empty() => quotes = Some(BTreeMap::new()),
            Ok(slots) => match sim.market.quotes(&slots) {
                Ok(values) => quotes = Some(values),
                Err(error) => {
                    eprintln!("[inventory] market quotes for character {id}: {error:#}");
                    message = "Market prices unavailable.".to_string();
                }
            },
            Err(error) => {
                eprintln!("[inventory] market slots for character {id}: {error}");
            }
        }
    }
    let message = InventoryUpdate::Snapshot {
        bag: &inventory.bag,
        message: &message,
        quotes: quotes.as_ref(),
    };
    sim.send(reply.conn, reply.sequence, &message);
}
