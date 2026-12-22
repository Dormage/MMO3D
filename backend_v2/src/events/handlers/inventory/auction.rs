//! Auction commands. Validation and bag changes run through the auction
//! service; successful settlements are published to every live session.

use anyhow::Result;

use crate::events::handlers::inventory::common as inventory_common;
use crate::events::handlers::inventory::market;
use crate::events::session::ClientReply;
use crate::events::{Event, InventoryEvent, InventoryRequest};
use crate::game::models::inventory::Inventory;
use crate::game::services::auction::{self, AuctionAction, AuctionError, Settlement};
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn edit(
    sim: &mut Sim,
    request: InventoryRequest,
    id: i64,
    price: i32,
    count: i32,
) -> Result<Vec<Event>> {
    run(sim, request, AuctionAction::Edit { id, price, count })
}

#[allow(clippy::too_many_arguments)]
pub(super) fn create(
    sim: &mut Sim,
    request: InventoryRequest,
    src: String,
    uid: i64,
    key: String,
    tier: i32,
    sell: Option<bool>,
    count: i32,
    price: i32,
) -> Result<Vec<Event>> {
    run(
        sim,
        request,
        AuctionAction::Create {
            src,
            uid,
            key,
            tier,
            sell,
            count,
            price,
        },
    )
}

pub(super) fn cancel(sim: &mut Sim, request: InventoryRequest, id: i64) -> Result<Vec<Event>> {
    run(sim, request, AuctionAction::Cancel { id })
}

pub(super) fn fill(
    sim: &mut Sim,
    request: InventoryRequest,
    id: i64,
    count: i32,
) -> Result<Vec<Event>> {
    run(sim, request, AuctionAction::Fill { id, count })
}

pub(super) fn invalid(sim: &mut Sim, request: InventoryRequest) -> Result<Vec<Event>> {
    run(sim, request, AuctionAction::Unknown)
}

fn run(sim: &mut Sim, request: InventoryRequest, action: AuctionAction) -> Result<Vec<Event>> {
    let Some(reply) = request.reply else {
        return Ok(Vec::new());
    };
    if request.combat == 2 {
        inventory_common::respond_inventory(
            sim,
            request.id,
            reply,
            "Finish active combat before using equipment or services.",
        );
        return Ok(Vec::new());
    }
    if !sim.world.near_service(request.id, 104) {
        inventory_common::respond_inventory(
            sim,
            request.id,
            reply,
            "Move closer to the auctioneer.",
        );
        return Ok(Vec::new());
    }
    let revision = request.rev.unwrap_or(i64::MIN);
    match auction::execute(sim, request.id, revision, &action) {
        Ok(settlement) => {
            publish(sim, reply, settlement);
            Ok(vec![Event::Inventory(InventoryEvent::Changed {
                id: request.id,
            })])
        }
        Err(AuctionError::Invalid(message)) => {
            inventory_common::respond_inventory(sim, request.id, reply, &message);
            Ok(Vec::new())
        }
        Err(AuctionError::Storage(error)) => {
            eprintln!("[auction] character {}: {error:#}", request.id);
            inventory_common::respond_inventory(sim, request.id, reply, "Inventory save failed.");
            Ok(Vec::new())
        }
    }
}

fn publish(sim: &mut Sim, reply: ClientReply, settlement: Settlement) {
    let Settlement {
        bags,
        changes,
        left,
        paid,
    } = settlement;

    // Install every changed bag before any peer packet can read live state.
    let active: Vec<i64> = sim
        .sessions
        .values()
        .map(|session| session.character_id)
        .collect();
    for id in active {
        let Some(bag) = bags.get(&id) else {
            continue;
        };
        if let Some(inventory) = sim.inventories.get_mut(&id) {
            inventory.bag = bag.clone();
        } else {
            sim.inventories.insert(id, Inventory::new(id, bag.clone()));
        }
    }

    let keys: Vec<ConnId> = sim.sessions.keys().copied().collect();
    for conn in keys {
        let Some((id, expires, ack)) = sim
            .sessions
            .get(&conn)
            .map(|session| (session.character_id, session.expires, session.ack))
        else {
            continue;
        };
        let is_actor = conn == reply.conn;
        let sequence = if is_actor { reply.sequence } else { ack };
        if expires == 0 {
            market::send_listings(sim, id, conn, sequence, &changes, false, paid > 0);
        }
        if is_actor {
            inventory_common::respond_receipt(
                sim,
                id,
                ClientReply {
                    conn,
                    sequence: reply.sequence,
                },
                left,
                paid,
            );
        } else if bags.contains_key(&id) {
            inventory_common::respond_inventory(
                sim,
                id,
                ClientReply {
                    conn,
                    sequence: ack,
                },
                "Your auction order traded.",
            );
        }
    }
}
