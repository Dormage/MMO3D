//! How a bot prices what it sells on the auction house.

use std::collections::BTreeMap;

use crate::wire::Order;

/// Opening price per tier. The Black Market pays about half more for gear than
/// its materials cost at these prices; see "Prices" in `docs/bots.md`.
const START: [f64; 6] = [8.0, 14.0, 22.0, 34.0, 55.0, 100.0];
/// Largest stack one order can hold.
pub const STACK: i32 = 99;

/// What a material of this tier usually costs.
pub fn usual(tier: i32) -> f64 {
    START[(tier.clamp(1, 6) - 1) as usize]
}

/// Below this the blacksmith would pay more than the bot asks, and buying from
/// bots to resell there would create gold.
pub fn floor(tier: i32) -> i64 {
    let start = usual(tier);
    (i64::from(tier) * 5 + 1).max((start * 0.4) as i64)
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
        let start = usual(tier) * greed;
        let low = floor(tier) as f64;
        let ask = match self.asks.get(key) {
            None => start,
            Some((ask, before)) if listed < *before => ask * 1.08,
            Some((ask, before)) if *before > 0 => ask * 0.93,
            Some((ask, _)) => *ask,
        }
        .clamp(low, start * 3.0);
        self.asks.insert(key.to_string(), (ask, listed));
        ask.round() as i64
    }

    /// Remember how much is listed after the visit.
    pub fn listed(&mut self, key: &str, count: i32) {
        if let Some((_, listed)) = self.asks.get_mut(key) {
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
        .max(floor(tier))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unsold_goods_get_cheaper_down_to_the_floor() {
        let mut prices = Prices::default();
        let first = prices.ask("scavenged_wood", 1, 0, 1.0);
        assert_eq!(first, 8);
        prices.listed("scavenged_wood", 40);
        let mut last = first;
        for _ in 0..40 {
            let ask = prices.ask("scavenged_wood", 1, 40, 1.0);
            assert!(ask <= last);
            last = ask;
        }
        assert_eq!(last, floor(1));
        assert!((1..=6).all(|tier| floor(tier) > i64::from(tier) * 5));
    }

    #[test]
    fn sales_raise_the_price() {
        let mut prices = Prices::default();
        let first = prices.ask("tempered_wood", 5, 0, 1.0);
        prices.listed("tempered_wood", 10);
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
        assert_eq!(ask(&[order(1, false, true)]), floor(2));
    }
}
