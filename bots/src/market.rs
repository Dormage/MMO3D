//! How a bot prices what it sells on the auction house.

use std::collections::BTreeMap;

use std::sync::LazyLock;

use serde::Deserialize;

use crate::trade;
use crate::wire::Order;

/// What an ingredient only monsters and chests drop is worth, by tier.
static SPECIAL: LazyLock<Vec<f64>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct File {
        special: Vec<f64>,
    }
    let file: File = serde_json::from_str(include_str!("../../data/black_market.json"))
        .expect("the market rules are readable");
    file.special
});

/// Opening price per tier. The Black Market pays about half more for gear than
/// its materials cost at these prices; see "Prices" in `docs/bots.md`.
const START: [f64; 6] = [8.0, 14.0, 22.0, 34.0, 55.0, 100.0];
/// Largest stack one order can hold.
pub const STACK: i32 = 99;

/// What a special ingredient usually costs.
pub fn special(tier: i32) -> f64 {
    let index = (tier.max(1) - 1) as usize;
    SPECIAL[index.min(SPECIAL.len() - 1)]
}

/// What a material usually costs.
pub fn usual(key: &str, tier: i32) -> f64 {
    let index = (tier.max(1) - 1) as usize;
    if trade::is_special(key) {
        special(tier)
    } else {
        START[index.min(START.len() - 1)]
    }
}

/// The lowest price a bot asks.
pub fn floor(key: &str, tier: i32) -> i64 {
    ((usual(key, tier) * 0.25) as i64).max(2)
}

/// The asking prices of one bot, learned from what sells.
#[derive(Default)]
pub struct Prices {
    asks: BTreeMap<String, (f64, i32)>,
}

impl Prices {
    /// Price for the next order. `listed` is what is still unsold of the
    /// bot's current order: stock that moved raises the price, stock that did
    /// not lowers it, never below the floor.
    pub fn ask(&mut self, key: &str, tier: i32, listed: i32, greed: f64) -> i64 {
        let start = usual(key, tier) * greed;
        let low = floor(key, tier) as f64;
        let name = format!("{key}_t{tier}");
        let ask = match self.asks.get(&name) {
            None => start,
            Some((ask, before)) if listed < *before => ask * 1.08,
            Some((ask, before)) if *before > 0 => ask * 0.93,
            Some((ask, _)) => *ask,
        }
        .clamp(low, start * 3.0);
        self.asks.insert(name, (ask, listed));
        ask.round() as i64
    }

    /// Remember how much is listed after the visit.
    pub fn listed(&mut self, key: &str, tier: i32, count: i32) {
        if let Some((_, listed)) = self.asks.get_mut(&format!("{key}_t{tier}")) {
            *listed = count;
        }
    }
}

/// Match a cheaper competitor instead of undercutting, so bots do not race
/// each other to the bottom.
pub fn against<'a>(ask: i64, key: &str, tier: i32, book: impl Iterator<Item = &'a Order>) -> i64 {
    book.filter(|order| order.sell && !order.mine && order.key == key && order.tier == tier)
        .map(|order| order.price)
        .min()
        .map_or(ask, |cheapest| ask.min(cheapest))
        .max(floor(key, tier))
}

/// Sell a special ingredient to whoever bids for it, if that is a fair price.
pub fn rare<'a>(ask: i64, key: &str, tier: i32, book: impl Iterator<Item = &'a Order>) -> i64 {
    if !trade::is_special(key) {
        return ask;
    }
    book.filter(|order| !order.sell && !order.mine && order.key == key && order.tier == tier)
        .map(|order| order.price)
        .max()
        .filter(|bid| *bid as f64 >= special(tier) * 0.8)
        .unwrap_or(ask)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unsold_goods_get_cheaper_down_to_the_floor() {
        let mut prices = Prices::default();
        let first = prices.ask("scavenged_wood", 1, 0, 1.0);
        assert_eq!(first, 8);
        prices.listed("scavenged_wood", 1, 40);
        let mut last = first;
        for _ in 0..40 {
            let ask = prices.ask("scavenged_wood", 1, 40, 1.0);
            assert!(ask <= last);
            last = ask;
        }
        assert_eq!(last, floor("scavenged_wood", 1));
        assert!((1..=6).all(|tier| floor("ore", tier) > 1));
    }

    #[test]
    fn special_ingredients_have_a_price_per_tier() {
        assert!(usual("razor_fang", 1) > usual("scavenged_wood", 1));
        assert!((1..5).all(|tier| usual("razor_fang", tier + 1) > usual("razor_fang", tier)));
        let mut prices = Prices::default();
        let low = prices.ask("razor_fang", 1, 0, 1.0);
        assert!(prices.ask("razor_fang", 3, 0, 1.0) > low);
        assert_eq!(prices.ask("razor_fang", 1, 0, 1.0), low);
    }

    #[test]
    fn special_ingredients_go_to_the_highest_bidder() {
        let bid = |price| Order {
            id: price,
            key: "razor_fang".into(),
            tier: 1,
            count: 1,
            price,
            sell: false,
            mine: false,
        };
        let book = [bid(90), bid(400)];
        assert_eq!(rare(24, "razor_fang", 1, book.iter()), 400);
        assert_eq!(rare(24, "razor_fang", 2, book.iter()), 24);
        assert_eq!(rare(24, "razor_fang", 1, [bid(3)].iter()), 24);
        assert_eq!(rare(8, "scavenged_wood", 1, book.iter()), 8);
    }

    #[test]
    fn sales_raise_the_price() {
        let mut prices = Prices::default();
        let first = prices.ask("tempered_wood", 5, 0, 1.0);
        prices.listed("tempered_wood", 5, 10);
        assert!(prices.ask("tempered_wood", 5, 2, 1.0) > first);
    }

    #[test]
    fn competitors_are_matched_but_not_below_the_floor() {
        let order = |price, mine, sell| Order {
            id: price,
            key: "seasoned_wood".into(),
            tier: 2,
            count: 5,
            price,
            sell,
            mine,
        };
        let ask = |book: &[Order]| against(20, "seasoned_wood", 2, book.iter());
        assert_eq!(ask(&[]), 20);
        assert_eq!(ask(&[order(17, false, true)]), 17);
        assert_eq!(ask(&[order(13, true, true), order(12, false, false)]), 20);
        assert_eq!(ask(&[order(1, false, true)]), floor("seasoned_wood", 2));
    }
}
