//! Auction listing packets shared by the initial frame, inventory refreshes,
//! and auction settlement broadcasts.

use serde::Serialize;

use crate::ids::ConnId;
use crate::protocol::{MessageType, Packet};
use crate::sim::state::Sim;
use crate::storage::auction::{AuctionRepository, Order};

#[derive(Serialize)]
struct Listing {
    id: i64,
    key: String,
    tier: i64,
    count: i64,
    price: i64,
    sell: bool,
    mine: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    #[serde(rename = "craftedBy")]
    crafted_by: Option<String>,
}

#[derive(Serialize)]
struct Page {
    reset: bool,
    last: bool,
    traded: bool,
    rows: Vec<Listing>,
}

/// Read the full open book and send a reset page to one viewer. A database
/// failure closes the connection like Java's `syncMarket`.
pub(crate) fn sync_market(sim: &Sim, viewer: i64, conn: ConnId, sequence: u16) {
    match AuctionRepository::new(sim.store.clone()).open_orders() {
        Ok(orders) => {
            let live = sim
                .sessions
                .get(&conn)
                .is_none_or(|session| session.expires == 0);
            if live {
                send_listings(sim, viewer, conn, sequence, &orders, true, false);
            }
        }
        Err(error) => {
            eprintln!("[auction] open orders: {error:#}");
            sim.disconnect(conn);
        }
    }
}

/// Send one or more `AUCTION_LISTINGS` pages. The empty book still produces
/// one page, matching Java's do-while loop.
pub(crate) fn send_listings(
    sim: &Sim,
    viewer: i64,
    conn: ConnId,
    sequence: u16,
    orders: &[Order],
    reset: bool,
    traded: bool,
) {
    let mut offset = 0;
    loop {
        let end = (offset + 128).min(orders.len());
        let rows = orders[offset..end]
            .iter()
            .map(|order| Listing {
                id: order.id,
                key: order.key.clone(),
                tier: order.tier,
                count: order.count,
                price: order.price,
                sell: order.sell,
                mine: order.owner == viewer,
                crafted_by: order.crafted_by.clone(),
            })
            .collect();
        let page = Page {
            reset: reset && offset == 0,
            last: end == orders.len(),
            traded,
            rows,
        };
        let body = serde_json::to_string(&page).expect("listing page serializes");
        if let Ok(packet) = Packet::new(sequence, MessageType::AuctionListings, body.into_bytes()) {
            sim.send(conn, packet);
        } else {
            eprintln!("[auction] building listing packet");
        }
        if end >= orders.len() {
            break;
        }
        offset = end;
    }
}
