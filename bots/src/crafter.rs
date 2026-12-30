//! Crafting: pick something the Black Market pays well for, buy the materials on
//! the auction house, make it at the bench and carry it over the roads to the
//! Black Market in another town. Whoever dies on the way loses the load.

use std::collections::BTreeMap;
use std::sync::LazyLock;
use std::time::Duration;

use rand::seq::IndexedRandom;
use serde::Deserialize;
use tokio::time::Instant;

use crate::client::Act;
use crate::market::{self, STACK};
use crate::trade;
use crate::wire::{Bag, Item, Order};
use crate::worker::{AUCTION_CREATE, AUCTION_EDIT, AUCTIONEER, BLACK_MARKET, Worker};

const BENCH: i32 = 102;
const CRAFT: u8 = 9;
const AUCTION_CANCEL: u8 = 19;

const SELL: u8 = 8;
const MARKET_QUOTES: u8 = 16;

/// The Black Market has to pay this much more than the materials cost. Some
/// loads never arrive.
const MARGIN: f64 = 1.3;
/// The most it bids for materials, compared to what they usually cost.
const HIGHEST_BID: f64 = 1.4;
/// Share of its free gold that may go into one piece.
const STAKE: f64 = 0.5;
/// What a second piece of the same kind brings, compared to the first.
const SAME: f64 = 0.7;
/// How long it waits for materials without getting any.
const TRYING: Duration = Duration::from_secs(1200);
/// How long an idea that did not work out stays off the list.
const GAVE_UP: Duration = Duration::from_secs(1200);
/// Finished pieces are not kept waiting longer than this.
const STALE: Duration = Duration::from_secs(1500);

#[derive(Debug, Deserialize)]
struct Recipe {
    key: String,
    tier: i32,
    group: String,
    cost: BTreeMap<String, i32>,
}

/// Where the Black Market is.
fn market_region() -> u8 {
    crate::region_code("ruins2").expect("a known map")
}

/// The first Black Market offers as multiples of what the materials cost, by
/// group and tier, for a crafter that has not been there yet.
static START: LazyLock<BTreeMap<String, f64>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct Rule {
        start: f64,
    }
    #[derive(Deserialize)]
    struct File {
        rules: BTreeMap<String, Rule>,
    }
    let file: File = serde_json::from_str(include_str!("../../data/black_market.json"))
        .expect("the market rules are readable");
    file.rules
        .into_iter()
        .map(|(name, rule)| (name, rule.start))
        .collect()
});

/// Tier of a refined material.
fn material_tier(key: &str) -> Option<i32> {
    trade::TRADES
        .iter()
        .find_map(|trade| trade.goods.iter().position(|good| *good == key))
        .map(|index| index as i32 + 1)
}

/// What is worth making, by the bench's name for it. The recipes are the ones
/// the game client shows.
static RECIPES: LazyLock<BTreeMap<String, Recipe>> = LazyLock::new(|| {
    let all: BTreeMap<String, Recipe> =
        serde_json::from_str(include_str!("../../data/crafting.json"))
            .expect("the recipes are readable");
    all.into_iter()
        .filter(|(_, recipe)| recipe.cost.keys().all(|key| material_tier(key).is_some()))
        .collect()
});

/// What these materials usually cost.
fn cost<'a>(materials: impl Iterator<Item = (&'a str, i32)>) -> f64 {
    materials
        .map(|(key, count)| f64::from(count) * market::usual(material_tier(key).unwrap_or(1)))
        .sum()
}

impl Recipe {
    /// What its materials usually cost.
    fn usual(&self) -> f64 {
        cost(self.cost.iter().map(|(key, count)| (key.as_str(), *count)))
    }

    /// What the Black Market pays for it on an ordinary day.
    fn standard(&self) -> i64 {
        let group = match self.group.as_str() {
            "Rings" | "Amulets & apparel" => "accessory",
            "Cloth & leather" | "Mail & plate" | "Shields" => "armor",
            _ => "weapon",
        };
        (START[&format!("{group}{}", self.tier)] * self.usual()) as i64
    }

    fn missing(&self, bag: &Bag) -> BTreeMap<&str, i32> {
        self.cost
            .iter()
            .map(|(key, count)| (key.as_str(), count - bag.count(key)))
            .filter(|(_, count)| *count > 0)
            .collect()
    }
}

/// A piece by name, with its article.
fn a(key: &str) -> String {
    let article = if key.starts_with(['a', 'e', 'i', 'o', 'u']) {
        "an"
    } else {
        "a"
    };
    format!("{article} {}", key.replace('_', " "))
}

fn is_stock(order: &Order) -> bool {
    order.mine && order.sell && material_tier(&order.key).is_none()
}

/// What to bid for the materials of a piece, compared to what they usually
/// cost, when the Black Market pays `price`. `None` if nobody would sell for
/// that.
fn bid(recipe: &Recipe, price: i64) -> Option<f64> {
    let share = (price as f64 / (recipe.usual() * MARGIN)).min(HIGHEST_BID);
    recipe
        .cost
        .keys()
        .map(|key| material_tier(key).unwrap_or(1))
        .all(|tier| market::usual(tier) * share >= market::floor(tier) as f64)
        .then_some(share)
}

/// A crafter's memory of its business.
#[derive(Default)]
pub struct Workshop {
    /// What it is making, how many materials were missing, and since when.
    project: Option<(&'static str, i32, Instant)>,
    /// Since when finished pieces lie in the bag.
    packed: Option<Instant>,
    /// It is on its way to the Black Market.
    leaving: bool,
    /// Ideas that did not work out.
    dropped: BTreeMap<&'static str, Instant>,
}

impl Worker<'_> {
    /// Pieces it made and still carries.
    fn merchandise(&self) -> Vec<(String, Item)> {
        self.client
            .view
            .bag
            .carried()
            .filter(|(_, item)| item.crafted)
            .map(|(slot, item)| (slot.clone(), item.clone()))
            .collect()
    }

    /// Whether it is carrying gear to the Black Market.
    pub fn delivering(&self) -> bool {
        self.trade.source == trade::Source::Bench
            && (self.workshop.leaving || !self.at_home())
            && !self.merchandise().is_empty()
    }

    /// What the Black Market pays for a piece, as far as it knows.
    fn worth(&self, name: &str) -> i64 {
        let standard = || RECIPES.get(name).map_or(0, Recipe::standard);
        match self.client.view.offers.get(name) {
            Some((price, _)) => *price,
            None => standard(),
        }
    }

    /// Gold that is not needed to replace its gear after a death.
    fn free_gold(&self) -> i64 {
        (self.client.view.bag.gold - self.outfit.cost()).max(0)
    }

    pub async fn craft(&mut self) -> Act<()> {
        self.workshop.leaving = false;
        if self.client.view.book.values().any(is_stock) {
            return self.withdraw_stock().await;
        }
        if let Some((name, before, since)) = self.workshop.project {
            let recipe = &RECIPES[name];
            let missing: i32 = recipe.missing(&self.client.view.bag).values().sum();
            if missing == 0 {
                return self.make(name).await;
            }
            if missing < before {
                self.workshop.project = Some((name, missing, Instant::now()));
            } else if since.elapsed() > TRYING {
                self.say(format!("found no materials for {}", a(&recipe.key)));
                self.workshop.dropped.insert(name, Instant::now());
                self.workshop.project = None;
            }
            return self.shop_for_materials().await;
        }
        let mut orders = self.client.view.book.values();
        if orders.any(|order| order.mine && !order.sell) {
            // Left over, and holding on to its gold.
            self.say("withdrawing old buy orders");
            return self.shop_for_materials().await;
        }
        let load = self.merchandise();
        if load.is_empty() {
            self.workshop.packed = None;
        } else {
            let since = *self.workshop.packed.get_or_insert_with(Instant::now);
            let value: i64 = load.iter().map(|(_, item)| self.worth(&item.name())).sum();
            // Never more than it can afford to lose.
            if load.len() >= self.persona.haul
                || value >= self.free_gold()
                || since.elapsed() > STALE
            {
                return self.leave().await;
            }
        }
        if let Some(name) = self.idea() {
            self.say(format!("wants to make {}", a(&RECIPES[name].key)));
            self.workshop.project = Some((name, i32::MAX, Instant::now()));
            return self.hesitate(3.0).await;
        }
        if !load.is_empty() {
            return self.leave().await;
        }
        self.say("found nothing worth making");
        self.rest(60.0).await
    }

    /// Set out for the Black Market.
    async fn leave(&mut self) -> Act<()> {
        let count = self.merchandise().len();
        self.workshop.leaving = true;
        self.workshop.packed = None;
        self.say(format!("taking {count} pieces to the Black Market"));
        self.hesitate(2.0).await
    }

    /// Get back what it once offered on the auction house.
    async fn withdraw_stock(&mut self) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        let stock: Vec<i64> = self
            .client
            .view
            .book
            .values()
            .filter(|order| is_stock(order))
            .map(|order| order.id)
            .collect();
        for id in stock {
            let done = self
                .client
                .bag(AUCTION_CANCEL, |body| body.i32(id as i32))
                .await?;
            if done.is_err() {
                self.report("take back a piece", done);
                return self.rest(30.0).await;
            }
            self.hesitate(1.0).await?;
        }
        self.say("took its gear off the auction house");
        Ok(())
    }

    /// Bring the finished pieces to the Black Market and sell them.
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
            self.workshop.leaving = false;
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

    /// Something to make that pays and that it can afford.
    fn idea(&mut self) -> Option<&'static str> {
        self.workshop.dropped.retain(|_, at| at.elapsed() < GAVE_UP);
        let groups: Vec<&str> = {
            let mut groups: Vec<_> = RECIPES.values().map(|it| it.group.as_str()).collect();
            groups.sort_unstable();
            groups.dedup();
            groups
        };
        let favourite = groups[(self.persona.taste >> 24) as usize % groups.len()];
        let stake = self.free_gold() as f64 * STAKE;
        let packed: Vec<String> = self
            .merchandise()
            .iter()
            .map(|(_, item)| item.name())
            .collect();
        let ideas: Vec<(&'static str, f64)> = RECIPES
            .iter()
            .filter(|(name, _)| !self.workshop.dropped.contains_key(name.as_str()))
            .filter_map(|(name, recipe)| {
                // Every sale makes the next one of the same kind cheaper.
                let same = packed.iter().filter(|piece| *piece == name).count();
                let worth = (self.worth(name) as f64 * SAME.powi(same as i32)) as i64;
                let share = bid(recipe, worth)?;
                let missing = recipe.missing(&self.client.view.bag);
                if cost(missing.into_iter()) * share > stake {
                    return None;
                }
                let taste = if recipe.group == favourite { 3.0 } else { 1.0 };
                // What is left for the walk, in all and compared to the cost.
                let profit = worth as f64 - recipe.usual() * share.min(1.0);
                let supply = 0.02 + self.supply(recipe).powi(2);
                Some((name.as_str(), taste * profit.max(1.0) * share * supply))
            })
            .collect();
        ideas
            .choose_weighted(&mut self.random, |(_, odds)| *odds)
            .ok()
            .map(|(name, _)| *name)
    }

    /// Share of the missing materials that somebody offers, from 0 to 1.
    fn supply(&self, recipe: &Recipe) -> f64 {
        let view = &self.client.view;
        let all: i32 = recipe.cost.values().sum();
        let missing = recipe.missing(&view.bag);
        let short: i32 = missing
            .iter()
            .map(|(key, count)| {
                let offered: i32 = view
                    .book
                    .values()
                    .filter(|order| order.sell && !order.mine && order.key == *key)
                    .map(|order| order.count)
                    .sum();
                (count - offered).max(0)
            })
            .sum();
        f64::from(all - short) / f64::from(all.max(1))
    }

    /// Put out one buy order per missing material and withdraw old ones. The
    /// auction house fills them at once from cheaper offers.
    async fn shop_for_materials(&mut self) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        let mut wanted = BTreeMap::new();
        if let Some((name, ..)) = self.workshop.project {
            let recipe = &RECIPES[name];
            let share = bid(recipe, self.worth(name)).unwrap_or(1.0);
            for (key, count) in recipe.missing(&self.client.view.bag) {
                let tier = material_tier(key).unwrap_or(1);
                let price = (market::usual(tier) * share).floor().max(1.0) as i64;
                wanted.insert(key, (tier, count.min(STACK), price));
            }
        }
        let bids: Vec<Order> = self
            .client
            .view
            .book
            .values()
            .filter(|order| order.mine && !order.sell)
            .cloned()
            .collect();
        for bid in bids {
            let id = bid.id as i32;
            let done = match wanted.remove(bid.key.as_str()) {
                Some((_, count, price)) if (count, price) == (bid.count, bid.price) => continue,
                Some((_, count, price)) => {
                    self.client
                        .bag(AUCTION_EDIT, |body| {
                            body.i32(id).i32(price as i32).i32(count)
                        })
                        .await?
                }
                None => self.client.bag(AUCTION_CANCEL, |body| body.i32(id)).await?,
            };
            self.report("change a buy order", done);
            self.hesitate(1.0).await?;
        }
        for (key, (tier, count, price)) in wanted {
            let done = self
                .client
                .bag(AUCTION_CREATE, |body| {
                    body.text("")
                        .i64(0)
                        .text(key)
                        .i32(tier)
                        .u8(0)
                        .i32(count)
                        .i32(price as i32)
                })
                .await?;
            self.report(&format!("buy {key}"), done);
            self.hesitate(1.2).await?;
        }
        let Some((name, ..)) = self.workshop.project else {
            return Ok(());
        };
        let recipe = &RECIPES[name];
        let missing: i32 = recipe.missing(&self.client.view.bag).values().sum();
        if missing > 0 {
            let all: i32 = recipe.cost.values().sum();
            self.say(format!(
                "buying materials for {}, {} of {all}",
                a(&recipe.key),
                all - missing
            ));
            self.rest(30.0).await?;
        }
        Ok(())
    }

    async fn make(&mut self, name: &'static str) -> Act<()> {
        if !self.visit(BENCH).await? {
            return Ok(());
        }
        let done = self
            .client
            .bag(CRAFT, |body| body.i32(BENCH).text(name).text(""))
            .await?;
        self.workshop.project = None;
        match done {
            Ok(()) => self.say(format!("made {}", a(&RECIPES[name].key))),
            Err(message) => self.say(format!("could not make {name}: {message}")),
        }
        self.hesitate(2.0).await
    }

    fn report(&self, what: &str, result: Result<(), String>) {
        if let Err(message) = result {
            self.say(format!("could not {what}: {message}"));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn knows_what_every_recipe_costs_and_brings() {
        // The best weapons need a shard from a boss.
        assert!(!RECIPES.contains_key("katana_t6"));
        for (name, recipe) in RECIPES.iter() {
            assert_eq!(*name, format!("{}_t{}", recipe.key, recipe.tier));
            // Nothing sells for less than the blacksmith gives for its
            // materials, or gear would be worth more in pieces.
            let scrap: i64 = recipe
                .cost
                .iter()
                .map(|(key, count)| i64::from(material_tier(key).unwrap() * 5 * count))
                .sum();
            assert!(recipe.standard() > scrap, "{name}");
        }
    }

    #[test]
    fn most_gear_is_worth_the_walk_at_standard_prices() {
        for tier in 1..=5 {
            let all: Vec<&Recipe> = RECIPES.values().filter(|it| it.tier == tier).collect();
            let good = |it: &&&Recipe| it.standard() as f64 > it.usual() * MARGIN;
            assert!(
                all.iter().filter(good).count() * 3 > all.len() * 2,
                "{tier}"
            );
        }
    }

    #[test]
    fn bids_no_more_than_the_piece_brings() {
        let recipe = &RECIPES["katana_t3"];
        let share = bid(recipe, recipe.standard()).unwrap();
        assert!(recipe.usual() * share * 1.2 < recipe.standard() as f64);
        // Nobody sells materials for less than the blacksmith pays.
        assert_eq!(bid(recipe, recipe.standard() / 4), None);
        assert_eq!(bid(recipe, 1_000_000), Some(HIGHEST_BID));
    }

    #[test]
    fn counts_what_is_missing() {
        let recipe = &RECIPES["mossbound_ring_t1"];
        let mut bag = Bag::default();
        assert_eq!(recipe.missing(&bag).values().sum::<i32>(), 9);
        let item = Item {
            uid: 1,
            key: "knowledge_dust".to_string(),
            tier: 1,
            count: 30,
            crafted: false,
        };
        bag.slots.insert("0".to_string(), item);
        assert_eq!(recipe.missing(&bag).values().sum::<i32>(), 4);
        assert!(!recipe.missing(&bag).contains_key("knowledge_dust"));
    }
}
