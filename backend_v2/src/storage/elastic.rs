//! The arithmetic of the Black Market, without any database.
//!
//! An offer is `material cost × start × level × (1 - glut) × purse`:
//! - `level` rises while nobody sells the item and falls a bit with every sale,
//!   so it settles where supply and demand meet.
//! - `glut` is the short memory: every sale takes a tenth off the next offer,
//!   and half of that is forgotten after twelve hours.
//! - the purse earns gold with the work players do. The emptier it is, the less
//!   is paid for everything.
//!
//! How many sales a price can take depends on how many people play. Players are
//! counted by the materials they gather, not by who is online.

use serde::{Deserialize, Serialize};

const HOUR_MS: f64 = 3_600_000.0;
/// Logs, ore and essences somebody gathers in an hour of ordinary play.
pub const GATHERED_PER_HOUR: f64 = 60.0;
/// The sales per day in the rules are meant for this many players.
pub const USUAL_PLAYERS: f64 = 30.0;
/// With fewer players than this, prices act as if there were this many.
const FEWEST_PLAYERS: f64 = 3.0;
/// A full purse is what this many players, or more if there are more, earn it
/// in a day. It has to be able to pay for a rare piece on a quiet server.
const PURSE_PLAYERS: f64 = 15.0;
/// The most a purse can hold, compared to a full one.
pub const FULLEST: f64 = 1.5;
/// Players of the last hours count, those of yesterday hardly do.
const MEMORY_HOURS: f64 = 12.0;
const GLUT_HALF_LIFE_HOURS: f64 = 12.0;
/// What one sale takes off the next offer for a while.
const GLUT_PER_SALE: f64 = 0.1;
/// The most one sale lowers the level, as a logarithm. Together with the glut
/// that is 30%, so that a price on a quiet server does not collapse at once.
const STEEPEST: f64 = 0.25;
/// Stock worth this many days of sales halves the speed of the rise.
const STOCK_DAYS: f64 = 7.0;

/// The rule for one kind of gear and tier.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Rule {
    /// The first offer, as a multiple of what the materials cost.
    pub start: f64,
    /// The lowest and highest offer of a full purse, as such multiples.
    pub lowest: f64,
    pub highest: f64,
    /// Sales per day of one item that hold its price with thirty players.
    pub daily_sales: f64,
    /// How much an unsold item gains per day, as a share.
    pub daily_rise: f64,
}

impl Rule {
    pub fn check(&self) -> Result<(), &'static str> {
        let all = [
            self.start,
            self.lowest,
            self.highest,
            self.daily_sales,
            self.daily_rise,
        ];
        if all.iter().any(|value| !value.is_finite()) {
            return Err("Use ordinary numbers.");
        }
        if self.lowest < 0.01 || self.lowest > self.start || self.start > self.highest {
            return Err("Prices need lowest ≤ start ≤ highest, and at least 0.01.");
        }
        if self.highest > 1000.0 {
            return Err("The highest price can be 1000 times the materials.");
        }
        if !(0.001..=10_000.0).contains(&self.daily_sales) {
            return Err("Sales per day must be from 0.001 to 10000.");
        }
        if !(0.0..=10.0).contains(&self.daily_rise) {
            return Err("The rise per day must be from 0% to 1000%.");
        }
        Ok(())
    }
}

/// What the dashboard sets for the market as a whole.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Tuning {
    /// Gold the purse earns per hour somebody plays.
    pub income: f64,
    /// Multiplies how many sales every price can take.
    pub demand: f64,
}

impl Tuning {
    pub fn check(&self) -> Result<(), &'static str> {
        if !(1.0..=1_000_000.0).contains(&self.income) {
            return Err("Income must be from 1 to 1000000 gold.");
        }
        if !(0.01..=100.0).contains(&self.demand) {
            return Err("Demand must be from 1% to 10000%.");
        }
        Ok(())
    }

    /// How many times the sales of the rules a price can take now.
    pub fn scale(&self, players: f64) -> f64 {
        self.demand * players.max(FEWEST_PLAYERS) / USUAL_PLAYERS
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
pub struct Purse {
    /// 1 is full. A share and not gold, so that a growing number of players
    /// makes the purse larger instead of emptier.
    pub fill: f64,
    /// How many people play, averaged over the last hours.
    pub players: f64,
    pub updated: i64,
    /// Pay as from a full purse, whatever is in it. The gold stays as it is
    /// until this is switched off.
    pub endless: bool,
}

impl Purse {
    pub fn at(self, now: i64) -> Self {
        let hours = (now - self.updated).max(0) as f64 / HOUR_MS;
        Self {
            players: self.players * (-hours / MEMORY_HOURS).exp(),
            updated: self.updated.max(now),
            ..self
        }
    }

    /// Gold in a full purse.
    pub fn full(&self, tuning: &Tuning) -> f64 {
        tuning.income * 24.0 * self.players.max(PURSE_PLAYERS)
    }

    pub fn gold(&self, tuning: &Tuning) -> f64 {
        self.fill.max(0.0) * self.full(tuning)
    }

    /// Somebody gathered this many materials.
    pub fn work(self, gathered: f64, now: i64, tuning: &Tuning) -> Self {
        let hours = gathered / GATHERED_PER_HOUR;
        let mut purse = self.at(now);
        purse.players += hours / MEMORY_HOURS;
        if !purse.endless {
            purse.fill = (purse.fill + hours * tuning.income / purse.full(tuning)).min(FULLEST);
        }
        purse
    }

    pub fn pay(self, gold: i64, now: i64, tuning: &Tuning) -> Self {
        let mut purse = self.at(now);
        if !purse.endless {
            purse.fill = (purse.fill - gold as f64 / purse.full(tuning)).max(0.0);
        }
        purse
    }
}

/// The price of one item.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
pub struct Price {
    /// 1 is the start price.
    pub level: f64,
    pub glut: f64,
    /// Sales per day that hold the price, as of the last change.
    pub sales: f64,
    pub updated: i64,
}

impl Price {
    pub fn new(rule: &Rule, scale: f64, now: i64) -> Self {
        Self {
            level: 1.0,
            glut: 0.0,
            sales: rule.daily_sales * scale,
            updated: now,
        }
    }

    pub fn at(self, rule: &Rule, stock: i64, now: i64) -> Self {
        let hours = (now - self.updated).max(0) as f64 / HOUR_MS;
        let enough = STOCK_DAYS * self.sales.max(1e-6);
        let rise = rule.daily_rise / (1.0 + stock.max(0) as f64 / enough);
        let (lowest, highest) = (rule.lowest / rule.start, rule.highest / rule.start);
        Self {
            level: (self.level * (rise * hours / 24.0).min(100.0).exp()).clamp(lowest, highest),
            glut: self.glut * 0.5_f64.powf(hours / GLUT_HALF_LIFE_HOURS),
            updated: self.updated.max(now),
            ..self
        }
    }

    /// What one sale leaves of the level and of the glut.
    fn effect(rule: &Rule, scale: f64) -> (f64, f64) {
        let fall = (rule.daily_rise / (rule.daily_sales * scale)).min(STEEPEST);
        // Among many players a single sale means less.
        let rest = (1.0 - GLUT_PER_SALE).powf(1.0 / scale.max(1.0));
        ((-fall).exp(), rest)
    }

    /// One was sold. Call `at` first.
    pub fn sell(self, rule: &Rule, scale: f64) -> Self {
        let (level, rest) = Self::effect(rule, scale);
        Self {
            level: (self.level * level).max(rule.lowest / rule.start),
            glut: 1.0 - (1.0 - self.glut) * rest,
            sales: rule.daily_sales * scale,
            ..self
        }
    }

    /// The offer of a full purse as a multiple of the start price.
    pub fn demand(&self) -> f64 {
        self.level * (1.0 - self.glut)
    }

    /// How many more can be sold before the item is worth less than at the start.
    pub fn wanted(&self, rule: &Rule, scale: f64) -> i32 {
        let demand = self.demand();
        if demand < 0.999 {
            return 0;
        }
        let (level, rest) = Self::effect(rule, scale);
        (1.0 + demand.max(1.0).ln() / -(level * rest).ln()).min(99.0) as i32
    }

    pub fn offer(&self, cost: f64, rule: &Rule, purse: &Purse, tuning: &Tuning) -> i64 {
        let full = cost * rule.start * self.demand();
        let gold = if purse.endless {
            full
        } else {
            (full * purse.fill.clamp(0.0, FULLEST)).min(purse.gold(tuning))
        };
        round(gold.min(f64::from(i32::MAX))).max(1)
    }
}

/// Three digits are enough, and the offer does not twitch with every sale of
/// something else.
fn round(gold: f64) -> i64 {
    let mut step = 1.0;
    while gold / step >= 1000.0 {
        step *= 10.0;
    }
    ((gold / step + 1e-9).floor() * step) as i64
}

#[cfg(test)]
mod tests {
    use super::*;

    const HOUR: i64 = 3_600_000;
    const DAY: i64 = 24 * HOUR;
    const TUNING: Tuning = Tuning {
        income: 3000.0,
        demand: 1.0,
    };

    fn rule(daily_sales: f64) -> Rule {
        Rule {
            start: 1.5,
            lowest: 0.4,
            highest: 8.0,
            daily_sales,
            daily_rise: 0.15,
        }
    }

    fn purse(players: f64) -> Purse {
        Purse {
            fill: 1.0,
            players,
            updated: 0,
            endless: false,
        }
    }

    #[test]
    fn unsold_items_get_dearer_and_sold_ones_cheaper() {
        let rule = rule(2.0);
        let price = Price::new(&rule, 1.0, 0);
        let offer = |price: Price| price.offer(1000.0, &rule, &purse(30.0), &TUNING);
        assert_eq!(offer(price), 1500);
        assert_eq!(offer(price.at(&rule, 0, DAY)), 1740);
        assert_eq!(offer(price.at(&rule, 0, 400 * DAY)), 8000);
        let mut sold = price;
        let mut last = offer(price);
        for _ in 0..60 {
            sold = sold.sell(&rule, 1.0);
            assert!(offer(sold) <= last);
            last = offer(sold);
        }
        assert!(last < 10, "a flood is worth next to nothing, not {last}");
        // The glut is forgotten within days, the lower level is not.
        let later = offer(sold.at(&rule, 0, 3 * DAY));
        assert!((500..1000).contains(&later), "{later}");
    }

    #[test]
    fn one_sale_never_takes_more_than_a_third() {
        for daily_sales in [4.0, 0.25] {
            let rule = rule(daily_sales);
            for players in [0.0, 30.0, 400.0] {
                let scale = TUNING.scale(players);
                let sold = Price::new(&rule, scale, 0).sell(&rule, scale);
                assert!(sold.demand() > 0.67, "{}", sold.demand());
            }
        }
    }

    #[test]
    fn the_usual_sales_hold_a_price() {
        let rule = rule(2.0);
        let mut price = Price::new(&rule, 1.0, 0);
        for half_day in 1..=60 {
            price = price.at(&rule, 0, half_day * DAY / 2).sell(&rule, 1.0);
        }
        assert!((price.level - 1.0).abs() < 0.01, "{}", price.level);
    }

    #[test]
    fn unopened_stock_slows_the_rise() {
        let rule = rule(2.0);
        let price = Price::new(&rule, 1.0, 0);
        let gain = |stock| price.at(&rule, stock, DAY).level.ln();
        assert!((gain(14) * 2.0 - gain(0)).abs() < 1e-9);
        assert!(gain(200) > 0.0);
    }

    #[test]
    fn a_quote_never_goes_stale_by_waiting() {
        let rule = rule(2.0);
        let price = Price::new(&rule, 1.0, 0).sell(&rule, 1.0).sell(&rule, 1.0);
        let mut last = 0;
        for minute in 0..3000 {
            let now = minute * 60_000;
            let offer = price
                .at(&rule, 3, now)
                .offer(777.0, &rule, &purse(30.0).at(now), &TUNING);
            assert!(offer >= last);
            last = offer;
        }
    }

    #[test]
    fn a_purse_cannot_pay_more_than_it_holds() {
        let rule = rule(0.25);
        let price = Price::new(&rule, 0.1, 0);
        let mut purse = purse(3.0);
        let mut paid = 0;
        for _ in 0..200 {
            let offer = price.offer(200_000.0, &rule, &purse, &TUNING);
            paid += offer;
            purse = purse.pay(offer, 0, &TUNING);
        }
        assert!(paid as f64 <= purse.full(&TUNING) + 200.0, "{paid}");
        // Work fills it again, but it does not hoard.
        assert!(purse.work(6000.0, 0, &TUNING).fill > 0.2);
        for day in 1..20 {
            purse = purse.work(20_000.0, day * DAY, &TUNING);
        }
        assert_eq!(purse.fill, FULLEST);
    }

    #[test]
    fn an_endless_purse_pays_the_full_price_and_keeps_its_gold() {
        let rule = rule(0.25);
        let price = Price::new(&rule, 0.1, 0);
        let mut purse = purse(3.0);
        purse.fill = 0.2;
        purse.endless = true;
        for _ in 0..50 {
            let offer = price.offer(200_000.0, &rule, &purse, &TUNING);
            assert_eq!(offer, 300_000);
            purse = purse.pay(offer, 0, &TUNING).work(500.0, 0, &TUNING);
        }
        assert_eq!(purse.fill, 0.2);
        purse.endless = false;
        assert!(price.offer(200_000.0, &rule, &purse, &TUNING) < 100_000);
    }

    #[test]
    fn players_are_counted_by_their_work() {
        let mut purse = purse(0.0);
        for hour in 0..72 {
            purse = purse.work(60.0 * 40.0, hour * HOUR, &TUNING);
        }
        assert!((purse.players - 41.6).abs() < 2.0, "{}", purse.players);
        assert!(purse.at(75 * DAY).players < 0.01);
    }

    /// A server with this many players who sell what they gather, for a month.
    /// `kinds` is how many items per tier they bother to make. Returns the gold
    /// paid per hour of play and the average price, compared to the start, both
    /// over the last ten days.
    fn month(players: f64, kinds: usize, endless: bool) -> (f64, f64) {
        // Tier, material cost, sales that hold the price, items in the game,
        // and share of the gathered value that ends up in the tier.
        let tiers: [(f64, f64, f64); 5] = [
            (95.0, 4.0, 0.25),
            (450.0, 3.0, 0.2),
            (2000.0, 2.0, 0.2),
            (8700.0, 1.0, 0.18),
            (38_000.0, 0.5, 0.17),
        ];
        let rules: Vec<Rule> = tiers.iter().map(|tier| rule(tier.1)).collect();
        let mut purse = Purse {
            endless,
            ..purse(players)
        };
        let scale = TUNING.scale(players);
        let mut prices: Vec<Vec<Price>> = rules
            .iter()
            .map(|rule| vec![Price::new(rule, scale, 0); 53])
            .collect();
        let mut material = [0.0; 5];
        let (mut gold, mut value) = (0.0, 0.0);
        for hour in 1..=30 * 24 {
            let now = hour * HOUR;
            purse = purse.work(players * GATHERED_PER_HOUR, now, &TUNING);
            for (tier, (cost, _, share)) in tiers.into_iter().enumerate() {
                // An hour gathers materials worth about 2000 gold.
                material[tier] += players * 2000.0 * share;
                while material[tier] >= cost {
                    let rule = &rules[tier];
                    let offer = |price: &Price| {
                        let price = price.at(rule, 0, now);
                        price.offer(cost, rule, &purse, &TUNING)
                    };
                    let known = &prices[tier][..kinds];
                    let best = (0..kinds).max_by_key(|&at| offer(&known[at])).unwrap();
                    let paid = offer(&prices[tier][best]);
                    // Nobody walks for less than half of the materials.
                    if (paid as f64) < cost / 2.0 {
                        material[tier] = material[tier].min(3.0 * cost);
                        break;
                    }
                    material[tier] -= cost;
                    let scale = TUNING.scale(purse.at(now).players);
                    let price = &mut prices[tier][best];
                    *price = price.at(rule, 0, now).sell(rule, scale);
                    purse = purse.pay(paid, now, &TUNING);
                    if hour > 20 * 24 {
                        gold += paid as f64;
                        value += cost * rule.start;
                    }
                }
            }
        }
        (gold / (players * 240.0), gold / value)
    }

    #[test]
    fn suits_a_handful_of_players_and_hundreds() {
        for players in [2.0, 8.0, 30.0, 120.0, 400.0] {
            let (diverse, price) = month(players, 53, false);
            let (narrow, low) = month(players, 2, false);
            println!(
                "{players:>4} players: {diverse:>5.0} gold/h at {price:.2} of the start price, \
                 {narrow:>5.0} gold/h at {low:.2} when all make the same two items"
            );
            let (free, high) = month(players, 53, true);
            let (flood, bottom) = month(players, 2, true);
            println!(
                "        endless: {free:>5.0} gold/h at {high:.2}, {flood:>5.0} at {bottom:.2}"
            );
            // Without the limit of the purse, the demand is what is left.
            if players >= 30.0 {
                assert!(flood < free * 0.7, "{players}: {flood} {free}");
            }
            // It never pays out more than the purse earns, and nearly all of it
            // to players who bring different things.
            assert!(diverse <= TUNING.income * 1.1, "{players}: {diverse}");
            assert!(diverse >= TUNING.income * 0.6, "{players}: {diverse}");
            // A few players cannot flood it, whatever they make.
            assert!(narrow <= TUNING.income * 1.2, "{players}: {narrow}");
            if players >= 30.0 {
                assert!(narrow < diverse * 0.7, "{players}: {narrow} {diverse}");
            }
        }
    }
}
