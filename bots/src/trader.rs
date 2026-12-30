//! Trading: buy gear on the auction house that the Black Market pays more for,
//! and carry it there over the roads. Whoever dies on the way loses the load.

use std::time::Duration;

use rand::seq::IndexedRandom;
use tokio::time::Instant;

use crate::client::Act;
use crate::crafter::{self, a};
use crate::trade::Source;
use crate::wire::{Item, Order};
use crate::worker::{AUCTIONEER, BLACK_MARKET, Worker};

const SELL: u8 = 8;
const MARKET_QUOTES: u8 = 16;

/// The Black Market has to pay this much more than the auction house asks.
/// Some loads never arrive.
const MARGIN: f64 = 1.15;
/// Share of its free gold that may go into one piece.
const STAKE: f64 = 0.5;
/// What a second piece of the same kind brings, compared to the first.
const SAME: f64 = 0.7;
/// Bought pieces are not kept waiting longer than this.
const STALE: Duration = Duration::from_secs(1200);

/// Where the Black Market is.
fn market_region() -> u8 {
    crate::region_code("ruins2").expect("a known map")
}

/// What a trader is about to carry.
#[derive(Default)]
pub struct Load {
    /// Since when it has something in the bag.
    packed: Option<Instant>,
    /// It is on its way to the Black Market.
    leaving: bool,
}

/// What the way to the Black Market brings with an offer, as a share of its
/// price. `None` if it is not worth the risk. `carried` counts the same pieces
/// in the bag: every sale makes the next one cheaper.
fn gain(offer: &Order, worth: i64, carried: usize) -> Option<f64> {
    let brings = worth as f64 * SAME.powi(carried as i32);
    let price = offer.price as f64;
    (brings > price * MARGIN).then_some(brings / price - 1.0)
}

impl Worker<'_> {
    /// Gear in the bag that is for sale.
    pub fn merchandise(&self) -> Vec<(String, Item)> {
        self.client
            .view
            .bag
            .carried()
            .filter(|(_, item)| crafter::is_gear(&item.key))
            .map(|(slot, item)| (slot.clone(), item.clone()))
            .collect()
    }

    /// Whether it is carrying gear to the Black Market.
    pub fn delivering(&self) -> bool {
        self.trade.source == Source::Market
            && (self.cargo.leaving || !self.at_home())
            && !self.merchandise().is_empty()
    }

    /// What the Black Market pays for a piece, as far as it knows.
    fn worth(&self, name: &str) -> i64 {
        match self.client.view.offers.get(name) {
            Some((price, _)) => *price,
            None => crafter::first_offer(name),
        }
    }

    /// Gold that is not needed to replace its gear after a death.
    pub fn free_gold(&self) -> i64 {
        (self.client.view.bag.gold - self.outfit.cost()).max(0)
    }

    /// Look for a bargain, or set out with what it has.
    pub async fn bargain(&mut self) -> Act<()> {
        self.cargo.leaving = false;
        let load = self.merchandise();
        if load.is_empty() {
            self.cargo.packed = None;
        } else {
            let since = *self.cargo.packed.get_or_insert_with(Instant::now);
            let value: i64 = load.iter().map(|(_, item)| self.worth(&item.name())).sum();
            // Never more than it can afford to lose.
            if load.len() >= self.persona.haul * 2
                || value >= self.free_gold() * 2
                || since.elapsed() > STALE
            {
                self.cargo.leaving = true;
                self.cargo.packed = None;
                let count = load.len();
                self.say(format!("taking {count} pieces to the Black Market"));
                return self.hesitate(2.0).await;
            }
        }
        // Somebody was faster last time, so the order is still open.
        let stale: Vec<i64> = {
            let own = self.client.view.book.values().filter(|order| order.mine);
            own.map(|order| order.id).collect()
        };
        if !stale.is_empty() {
            if self.visit(AUCTIONEER).await? {
                for id in stale {
                    self.cancel(id).await?;
                }
            }
            return Ok(());
        }
        let Some(offer) = self.find_bargain(&load) else {
            // Too poor to buy anything and nothing to sell.
            if load.is_empty() && self.free_gold() < 100 {
                return self.earn_coins().await;
            }
            self.say("waiting for a bargain");
            return self.rest(40.0).await;
        };
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        let before = self.merchandise().len();
        let bought = self.bid(&offer.key, offer.tier, 1, offer.price).await?;
        self.client.pause(Duration::from_millis(500)).await?;
        match bought {
            Ok(()) if self.merchandise().len() > before => {
                self.say(format!("bought {} for {}", a(&offer.key), offer.price));
            }
            Ok(()) => {}
            Err(message) => {
                self.say(format!("could not buy {}: {message}", a(&offer.key)));
                return self.rest(15.0).await;
            }
        }
        self.hesitate(2.0).await
    }

    /// An offer the Black Market pays more for. Better ones are likelier.
    fn find_bargain(&mut self, load: &[(String, Item)]) -> Option<Order> {
        let stake = (self.free_gold() as f64 * STAKE) as i64;
        let bargains: Vec<(&Order, f64)> = self
            .client
            .view
            .book
            .values()
            .filter(|order| order.sell && !order.mine && order.price <= stake)
            .filter_map(|order| {
                let name = format!("{}_t{}", order.key, order.tier);
                let same = load.iter().filter(|(_, it)| it.name() == name).count();
                Some((order, gain(order, self.worth(&name), same)?))
            })
            .collect();
        bargains
            .choose_weighted(&mut self.random, |(_, gain)| *gain)
            .ok()
            .map(|(order, _)| (*order).clone())
    }

    /// Bring the load to the Black Market and sell it.
    pub async fn deliver(&mut self) -> Act<()> {
        let market = market_region();
        if self.client.view.region != market {
            return self.travel(market).await;
        }
        self.set_out().await?;
        if !self.visit(BLACK_MARKET).await? {
            return Ok(());
        }
        let mut earned = 0;
        for (slot, item) in self.merchandise() {
            let Some(price) = self.sell_piece(&slot, &item).await? else {
                self.say(format!("could not sell {}", a(&item.key)));
                self.rest(15.0).await?;
                continue;
            };
            earned += price;
            self.say(format!("sold {} for {price} gold", a(&item.key)));
            self.hesitate(1.5).await?;
        }
        if self.merchandise().is_empty() {
            self.cargo.leaving = false;
            self.say(format!("earned {earned} gold at the Black Market"));
        }
        Ok(())
    }

    /// Ask for the price and take it. Somebody else may sell in between.
    async fn sell_piece(&mut self, slot: &str, item: &Item) -> Act<Option<i64>> {
        for _ in 0..4 {
            self.client.view.offers.clear();
            if self.client.bag(MARKET_QUOTES, |body| body).await?.is_err() {
                break;
            }
            self.client
                .until(Duration::from_secs(3), |view| !view.offers.is_empty())
                .await?;
            let Some((price, _)) = self.client.view.offers.get(&item.name()).copied() else {
                break;
            };
            let sold = self
                .client
                .bag(SELL, |body| {
                    body.i32(BLACK_MARKET)
                        .text("")
                        .text(slot)
                        .i64(item.uid)
                        .i32(price as i32)
                })
                .await?;
            if sold.is_ok() {
                return Ok(Some(price));
            }
            self.hesitate(1.0).await?;
        }
        Ok(None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_what_pays_for_the_risk_is_a_bargain() {
        let offer = |price| Order {
            id: 1,
            key: "mace".to_string(),
            tier: 1,
            count: 1,
            price,
            sell: true,
            mine: false,
        };
        assert!(gain(&offer(100), 150, 0).unwrap() > gain(&offer(120), 150, 0).unwrap());
        assert_eq!(gain(&offer(140), 150, 0), None);
        // A second one of the same kind brings less.
        assert_eq!(gain(&offer(100), 150, 1), None);
    }

    #[test]
    fn a_crafters_first_price_leaves_a_trader_something() {
        let price = (crafter::usual_cost("mace", 2) * 1.25) as i64;
        let worth = crafter::first_offer("mace_t2");
        assert!(worth as f64 > price as f64 * MARGIN);
    }
}
