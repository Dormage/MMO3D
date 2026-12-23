//! Auction listing packets shared by the initial frame, inventory refreshes,
//! and auction settlement broadcasts.

use crate::ids::ConnId;
use crate::protocol::messages::auction_listings::{AuctionListings, Listing};
use crate::sim::state::Sim;
use crate::storage::auction::{AuctionRepository, Order};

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
        let page = AuctionListings {
            reset: reset && offset == 0,
            last: end == orders.len(),
            traded,
            rows,
        };
        sim.send(conn, sequence, &page);
        if end >= orders.len() {
            break;
        }
        offset = end;
    }
}
