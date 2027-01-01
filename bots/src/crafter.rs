//! Crafting: pick something that sells, buy the materials on the auction house,
//! make it at the bench and offer it on the auction house. Crafters never leave
//! town. Traders carry the gear to the Black Market.

use std::collections::BTreeMap;
use std::sync::LazyLock;
use std::time::Duration;

use rand::seq::IndexedRandom;
use serde::Deserialize;
use tokio::time::Instant;

use crate::client::Act;
use crate::market::{self, STACK};
use crate::trade;
use crate::wire::{Bag, Order};
use crate::worker::{AUCTION_CREATE, AUCTION_EDIT, AUCTIONEER, Worker};

const BENCH: i32 = 102;
const CRAFT: u8 = 9;

/// The least a piece has to bring, compared to its materials.
const LOWEST: f64 = 1.05;
/// The most it ever asks, compared to the materials.
const HIGHEST: f64 = 6.0;
/// What the most modest crafter first asks, compared to the materials.
const MARKUP: f64 = 1.12;
/// The most it bids for materials, compared to what they usually cost.
const HIGHEST_BID: f64 = 1.4;
/// Share of its gold that may go into one piece.
const STAKE: f64 = 0.5;
/// How much less it likes a piece when nobody sells its special ingredient. It
/// still asks for one now and then, so that hunters see what is wanted.
const RARELY: f64 = 0.03;
/// The same when a buyer waits for the piece.
const COMMISSIONED: f64 = 0.4;
/// What a crafter keeps of the price when it bids for a special ingredient.
const CUT: f64 = 1.12;
/// Share of the most it would pay for a special ingredient that it offers at
/// first. It offers everything after `EAGER`.
const OPENING: f64 = 0.75;
const EAGER: Duration = Duration::from_secs(480);
/// How long it waits for a special ingredient while a buyer waits for the piece.
const DEVOTED: Duration = Duration::from_secs(3600);
/// Share of its gold that may go into a piece somebody has ordered.
const SAFE_STAKE: f64 = 0.9;
/// How long it waits for materials without getting any.
const TRYING: Duration = Duration::from_secs(1200);
/// How long an idea that did not work out stays off the list.
const GAVE_UP: Duration = Duration::from_secs(1200);
/// A piece nobody bought for this long gets cheaper.
const SHELF_LIFE: Duration = Duration::from_secs(900);

#[derive(Debug, Deserialize)]
struct Recipe {
    key: String,
    tier: i32,
    group: String,
    cost: BTreeMap<String, i32>,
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

/// Tier of a refined material. Special ingredients have the tier of the piece.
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
        .filter(|(_, recipe)| {
            let known = |key: &String| material_tier(key).is_some() || trade::is_special(key);
            recipe.cost.keys().all(known)
        })
        .collect()
});

/// What a piece's materials usually cost.
pub fn usual_cost(key: &str, tier: i32) -> f64 {
    RECIPES
        .get(&format!("{key}_t{tier}"))
        .map_or(0.0, Recipe::usual)
}

/// How much more another buyer must pay before a crafter changes its plans.
const BETTER: f64 = 2.0;

/// Whether somebody sells the special ingredient this piece takes.
pub fn within_reach(key: &str, tier: i32, book: &BTreeMap<i64, Order>) -> bool {
    let sold = |part: &String| {
        let mut offers = book.values().filter(|order| order.sell);
        !trade::is_special(part) || offers.any(|it| it.key == *part && it.tier == tier)
    };
    RECIPES
        .get(&format!("{key}_t{tier}"))
        .is_some_and(|recipe| recipe.cost.keys().all(sold))
}

/// The special ingredient a piece takes.
pub fn ingredient(key: &str, tier: i32) -> Option<&'static str> {
    let recipe = RECIPES.get(&format!("{key}_t{tier}"))?;
    let mut parts = recipe.cost.keys().map(String::as_str);
    parts.find(|part| trade::is_special(part))
}

/// What a special ingredient is worth to somebody who waits for a piece made of
/// it, 0 if nobody does.
pub fn sought(key: &str, tier: i32, book: &BTreeMap<i64, Order>) -> f64 {
    RECIPES
        .values()
        .filter(|recipe| recipe.tier == tier && recipe.cost.contains_key(key))
        .filter(|recipe| recipe.ordered(book).is_some())
        .map(|recipe| recipe.worth(book))
        .fold(0.0, f64::max)
}

/// What the Black Market first pays for a piece, 0 for one it does not know.
pub fn first_offer(name: &str) -> i64 {
    RECIPES.get(name).map_or(0, Recipe::standard)
}

/// Whether this is something to wear, not a material.
pub fn is_gear(key: &str) -> bool {
    RECIPES.contains_key(&format!("{key}_t1"))
}

/// What `count` of a material cost each right now: the price of the last one
/// it would get, or the usual price if there are not enough.
fn price_now<'a>(key: &str, tier: i32, count: i32, book: impl Iterator<Item = &'a Order>) -> f64 {
    let mut offers: Vec<(i64, i32)> = book
        .filter(|order| order.sell && !order.mine && order.key == key && order.tier == tier)
        .map(|order| (order.price, order.count))
        .collect();
    offers.sort_unstable();
    let mut left = count;
    for (price, count) in offers {
        left -= count;
        if left <= 0 {
            return price as f64;
        }
    }
    market::usual(key, tier)
}

impl Recipe {
    /// The tier it takes of a material.
    fn tier_of(&self, key: &str) -> i32 {
        material_tier(key).unwrap_or(self.tier)
    }

    /// What its materials usually cost.
    fn usual(&self) -> f64 {
        self.cost
            .iter()
            .map(|(key, count)| f64::from(*count) * market::usual(key, self.tier_of(key)))
            .sum()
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

    /// Pieces that sell alike.
    fn kind(&self) -> String {
        format!("{} {}", self.group, self.tier)
    }

    fn missing(&self, bag: &Bag) -> BTreeMap<&str, i32> {
        self.cost
            .iter()
            .map(|(key, count)| (key.as_str(), count - bag.count_tier(key, self.tier_of(key))))
            .filter(|(_, count)| *count > 0)
            .collect()
    }

    /// Whether it has or could buy the special ingredient.
    fn obtainable(&self, bag: &Bag, book: &BTreeMap<i64, Order>) -> bool {
        let missing = self.missing(bag);
        let mut special = missing.keys().filter(|key| trade::is_special(key));
        special.all(|key| {
            book.values().any(|order| {
                order.sell && !order.mine && order.key == *key && order.tier == self.tier
            })
        })
    }

    /// Whether it takes a special ingredient that nobody is asking for.
    fn unclaimed(&self, book: &BTreeMap<i64, Order>) -> bool {
        let mut special = self.cost.keys().filter(|key| trade::is_special(key));
        special.any(|key| {
            let mut bids = book.values().filter(|it| !it.sell);
            !bids.any(|it| it.key == *key && it.tier == self.tier)
        })
    }

    /// The most somebody offers for this piece.
    fn ordered(&self, book: &BTreeMap<i64, Order>) -> Option<i64> {
        book.values()
            .filter(|it| !it.sell && !it.mine && it.key == self.key && it.tier == self.tier)
            .map(|it| it.price)
            .max()
    }

    /// The most its special ingredient is worth: what a buyer pays for the piece,
    /// without the other materials and the crafter's share.
    fn worth(&self, book: &BTreeMap<i64, Order>) -> f64 {
        let others: f64 = self
            .cost
            .iter()
            .filter(|(key, _)| !trade::is_special(key))
            .map(|(key, count)| {
                let tier = self.tier_of(key);
                let most = market::usual(key, tier) * HIGHEST_BID;
                f64::from(*count) * price_now(key, tier, *count, book.values()).min(most).ceil()
            })
            .sum();
        let ordered = self.ordered(book).map_or(0.0, |it| it as f64 / CUT);
        (ordered - others).max(market::special(self.tier) * HIGHEST_BID)
    }

    /// What it offers for each of these materials. For a special ingredient that
    /// nobody sells it offers the share `eager` of what it is worth.
    fn bids<'a>(
        &self,
        materials: &BTreeMap<&'a str, i32>,
        book: &BTreeMap<i64, Order>,
        eager: f64,
    ) -> BTreeMap<&'a str, i64> {
        materials
            .iter()
            .map(|(key, count)| {
                let tier = self.tier_of(key);
                if trade::is_special(key) {
                    let worth = self.worth(book);
                    let mut offers = book.values().filter(|it| it.sell && !it.mine);
                    let sold = offers.any(|it| it.key == *key && it.tier == tier);
                    let bid = if sold {
                        price_now(key, tier, *count, book.values()).min(worth)
                    } else {
                        (worth * eager).max(market::special(tier))
                    };
                    return (*key, bid.max(1.0) as i64);
                }
                let most = market::usual(key, tier) * HIGHEST_BID;
                let price = price_now(key, tier, *count, book.values()).min(most);
                (*key, price.ceil().max(1.0) as i64)
            })
            .collect()
    }

    /// What all of its materials cost now.
    fn cost_now(&self, book: &BTreeMap<i64, Order>) -> f64 {
        let all = self
            .cost
            .iter()
            .map(|(key, count)| (key.as_str(), *count))
            .collect();
        let mut bids = self.bids(&all, book, 1.0);
        if self.worth(book) <= market::special(self.tier) * HIGHEST_BID {
            // Without a good buyer it counts on a usual price.
            for (key, bid) in bids.iter_mut().filter(|(key, _)| trade::is_special(key)) {
                *bid = (*bid).min(price_now(key, self.tier, 1, book.values()) as i64);
            }
        }
        all.iter()
            .map(|(key, count)| f64::from(*count) * bids[key] as f64)
            .sum()
    }

    /// The price to ask. Somebody who waits for just this gets it for what
    /// they offer, and a cheaper seller is matched.
    fn ask(&self, markup: f64, book: &BTreeMap<i64, Order>) -> i64 {
        let cost = self.cost_now(book);
        let low = (cost * LOWEST).ceil() as i64;
        let ask = (cost * markup) as i64;
        let same = |order: &&Order| !order.mine && order.key == self.key && order.tier == self.tier;
        let others = || book.values().filter(same);
        let bid = others()
            .filter(|order| !order.sell)
            .map(|it| it.price)
            .max();
        if let Some(bid) = bid.filter(|bid| *bid >= low) {
            return bid;
        }
        let rival = others().filter(|order| order.sell).map(|it| it.price).min();
        ask.min(rival.unwrap_or(ask)).max(low)
    }

    /// How much the auction house needs one more of these. Every one on offer
    /// makes the next less welcome.
    fn demand(&self, book: &BTreeMap<i64, Order>) -> f64 {
        let same = |sell: bool| {
            let all = book.values().filter(move |order| order.sell == sell);
            all.filter(|order| order.key == self.key && order.tier == self.tier)
                .count() as i32
        };
        let offered = same(true);
        if same(false) > offered {
            return 25.0;
        }
        // Everybody starts with these, and dies with them.
        let staple = if self.tier == 1 { 2.0 } else { 1.0 };
        staple * 0.3_f64.powi(offered)
    }
}

/// A piece by name, with its article.
pub fn a(key: &str) -> String {
    let article = if key.starts_with(['a', 'e', 'i', 'o', 'u']) {
        "an"
    } else {
        "a"
    };
    format!("{article} {}", key.replace('_', " "))
}

fn is_stock(order: &Order) -> bool {
    order.mine && order.sell && is_gear(&order.key)
}

/// A crafter's memory of its business.
#[derive(Default)]
pub struct Workshop {
    /// What it is making, how many materials were missing, and since when.
    project: Option<(&'static str, i32, Instant)>,
    /// Ideas that did not work out.
    dropped: BTreeMap<&'static str, Instant>,
    /// Its pieces on the auction house by order, with their recipe and since
    /// when they have their price.
    shelf: BTreeMap<i64, (String, Instant)>,
    /// What it asks compared to the materials, by kind of piece.
    markups: BTreeMap<String, f64>,
}

impl Workshop {
    /// Compare the shelf with the auction house. What is gone was sold, so the
    /// next piece of the kind costs more.
    fn take_stock(&mut self, book: &BTreeMap<i64, Order>, first: f64) {
        let stock: BTreeMap<i64, String> = book
            .values()
            .filter(|order| is_stock(order))
            .map(|order| (order.id, format!("{}_t{}", order.key, order.tier)))
            .collect();
        let sold: Vec<i64> = {
            let gone = self.shelf.keys().filter(|id| !stock.contains_key(id));
            gone.copied().collect()
        };
        for id in sold {
            let Some((name, _)) = self.shelf.remove(&id) else {
                continue;
            };
            self.learn(&name, 1.08, first);
        }
        for (id, name) in stock {
            self.shelf.entry(id).or_insert((name, Instant::now()));
        }
    }

    fn learn(&mut self, name: &str, change: f64, first: f64) {
        if let Some(recipe) = RECIPES.get(name) {
            let markup = self.markups.entry(recipe.kind()).or_insert(first);
            *markup = (*markup * change).clamp(LOWEST, HIGHEST);
        }
    }

    fn markup(&self, recipe: &Recipe, first: f64) -> f64 {
        self.markups.get(&recipe.kind()).copied().unwrap_or(first)
    }

    /// Pieces nobody wanted for a while.
    fn dusty(&self) -> Vec<i64> {
        self.shelf
            .iter()
            .filter(|(_, (_, since))| since.elapsed() > SHELF_LIFE)
            .map(|(id, _)| *id)
            .collect()
    }
}

impl Worker<'_> {
    /// What it first asks for a piece, compared to the materials.
    fn first_markup(&self) -> f64 {
        MARKUP + (self.persona.greed - 0.9) * 0.4
    }

    pub async fn craft(&mut self) -> Act<()> {
        let first = self.first_markup();
        self.workshop.take_stock(&self.client.view.book, first);
        if !self.merchandise().is_empty() {
            return self.offer().await;
        }
        if let Some(name) = self.opportunity() {
            self.say(format!(
                "can make {} for a buyer right now",
                a(&RECIPES[name].key)
            ));
            self.workshop.project = Some((name, i32::MAX, Instant::now()));
            return self.shop_for_materials().await;
        }
        if let Some(name) = self.calling() {
            self.say(format!("taking an order for {}", a(&RECIPES[name].key)));
            self.workshop.project = Some((name, i32::MAX, Instant::now()));
            return self.shop_for_materials().await;
        }
        if let Some((name, before, since)) = self.workshop.project {
            let recipe = &RECIPES[name];
            let missing: i32 = recipe.missing(&self.client.view.bag).values().sum();
            if missing == 0 {
                return self.make(name).await;
            }
            if missing < before {
                self.workshop.project = Some((name, missing, Instant::now()));
            } else if since.elapsed() > self.patience(recipe) {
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
        if !self.workshop.dusty().is_empty() {
            if self.visit(AUCTIONEER).await? {
                self.reprice().await?;
            }
            return Ok(());
        }
        let listed = self.workshop.shelf.len();
        if listed >= 6 + self.persona.haul * 2 {
            self.say(format!("waiting for buyers, {listed} pieces on offer"));
            return self.rest(60.0).await;
        }
        if let Some(name) = self.idea() {
            self.say(format!("wants to make {}", a(&RECIPES[name].key)));
            self.workshop.project = Some((name, i32::MAX, Instant::now()));
            return self.hesitate(3.0).await;
        }
        if listed == 0 && self.client.view.bag.gold < 60 {
            return self.earn_coins().await;
        }
        self.say("found nothing worth making");
        self.rest(60.0).await
    }

    /// While it waits for a special ingredient: a piece with a buyer whose
    /// ingredient is for sale, and that brings a profit.
    fn opportunity(&self) -> Option<&'static str> {
        let (current, ..) = self.workshop.project?;
        let view = &self.client.view;
        if RECIPES[current].obtainable(&view.bag, &view.book) {
            return None;
        }
        let bids = view.book.values().filter(|it| it.mine && !it.sell);
        let held: i64 = bids.map(|it| it.price * i64::from(it.count)).sum();
        let gold = (view.bag.gold + held) as f64 * SAFE_STAKE;
        RECIPES
            .iter()
            .filter(|(name, recipe)| {
                name.as_str() != current
                    && !self.workshop.dropped.contains_key(name.as_str())
                    && recipe.cost.keys().any(|key| trade::is_special(key))
                    && recipe.obtainable(&view.bag, &view.book)
            })
            .filter_map(|(name, recipe)| {
                let price = recipe.ordered(&view.book)? as f64;
                let cost = recipe.cost_now(&view.book);
                let fine = cost <= gold && price > cost * LOWEST;
                fine.then_some((name.as_str(), price - cost))
            })
            .max_by(|a, b| a.1.total_cmp(&b.1))
            .map(|(name, _)| name)
    }

    /// While it waits for a special ingredient: a piece somebody pays far more
    /// for, and whose ingredient no crafter is asking for yet.
    fn calling(&self) -> Option<&'static str> {
        let (current, ..) = self.workshop.project?;
        let view = &self.client.view;
        if RECIPES[current].obtainable(&view.bag, &view.book) {
            return None;
        }
        let bids = view.book.values().filter(|it| it.mine && !it.sell);
        let held: i64 = bids.map(|it| it.price * i64::from(it.count)).sum();
        let gold = (view.bag.gold + held) as f64 * SAFE_STAKE;
        let now = RECIPES[current].ordered(&view.book).unwrap_or(0) as f64;
        let usual = market::special(RECIPES[current].tier);
        RECIPES
            .iter()
            .filter(|(name, _)| !self.workshop.dropped.contains_key(name.as_str()))
            .filter(|(_, recipe)| recipe.unclaimed(&view.book))
            .filter_map(|(name, recipe)| {
                let price = recipe.ordered(&view.book)? as f64;
                let cost = recipe.cost_now(&view.book);
                let fine = cost <= gold && price > cost * LOWEST && price > now.max(usual) * BETTER;
                fine.then_some((name.as_str(), price))
            })
            .max_by(|a, b| a.1.total_cmp(&b.1))
            .map(|(name, _)| name)
    }

    /// How long it waits for materials. With a buyer and everything else in the
    /// bag only the special ingredient is missing, and that takes time.
    fn patience(&self, recipe: &Recipe) -> Duration {
        let view = &self.client.view;
        let missing = recipe.missing(&view.bag);
        let rare = missing.keys().all(|key| trade::is_special(key));
        if rare && recipe.ordered(&view.book).is_some() {
            DEVOTED
        } else {
            TRYING
        }
    }

    /// Put its finished pieces on the auction house.
    async fn offer(&mut self) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        for (slot, item) in self.merchandise() {
            let Some(recipe) = RECIPES.get(&item.name()) else {
                continue;
            };
            let markup = self.workshop.markup(recipe, self.first_markup());
            let price = recipe.ask(markup, &self.client.view.book);
            let done = self
                .client
                .bag(AUCTION_CREATE, |body| {
                    body.text(&slot)
                        .i64(item.uid)
                        .text(&item.key)
                        .i32(item.tier)
                        .u8(1)
                        .i32(1)
                        .i32(price as i32)
                })
                .await?;
            if let Err(message) = done {
                self.say(format!("could not offer {}: {message}", a(&item.key)));
                return self.rest(30.0).await;
            }
            self.say(format!("offers {} for {price} gold", a(&item.key)));
            self.hesitate(1.5).await?;
        }
        self.reprice().await
    }

    /// Make cheaper what nobody bought. Never less than the materials cost.
    async fn reprice(&mut self) -> Act<()> {
        let first = self.first_markup();
        for id in self.workshop.dusty() {
            let Some(order) = self.client.view.book.get(&id).cloned() else {
                continue;
            };
            let name = format!("{}_t{}", order.key, order.tier);
            self.workshop.learn(&name, 0.98, first);
            self.workshop
                .shelf
                .insert(id, (name.clone(), Instant::now()));
            let Some(recipe) = RECIPES.get(&name) else {
                continue;
            };
            let book = &self.client.view.book;
            let low = (recipe.cost_now(book) * LOWEST).ceil() as i64;
            let ask = recipe.ask(self.workshop.markup(recipe, first), book);
            let price = ((order.price as f64 * 0.93) as i64).min(ask).max(low);
            if price >= order.price {
                continue;
            }
            let done = self
                .client
                .bag(AUCTION_EDIT, |body| {
                    body.i32(id as i32).i32(price as i32).i32(order.count)
                })
                .await?;
            self.report("lower a price", done);
            self.hesitate(1.0).await?;
        }
        Ok(())
    }

    /// Something to make that sells and that it can afford.
    fn idea(&mut self) -> Option<&'static str> {
        self.workshop.dropped.retain(|_, at| at.elapsed() < GAVE_UP);
        let groups: Vec<&str> = {
            let mut groups: Vec<_> = RECIPES.values().map(|it| it.group.as_str()).collect();
            groups.sort_unstable();
            groups.dedup();
            groups
        };
        let favourite = groups[(self.persona.taste >> 24) as usize % groups.len()];
        let view = &self.client.view;
        let stake = view.bag.gold as f64 * STAKE;
        let first = self.first_markup();
        let ideas: Vec<(&'static str, f64)> = RECIPES
            .iter()
            .filter(|(name, _)| !self.workshop.dropped.contains_key(name.as_str()))
            .filter_map(|(name, recipe)| {
                let cost = recipe.cost_now(&view.book);
                // With little gold it can still afford the cheapest pieces.
                let gold = view.bag.gold as f64;
                let ordered = recipe.ordered(&view.book).is_some();
                let stake = if ordered { gold * SAFE_STAKE } else { stake };
                if cost > stake.max(100.0).min(gold) {
                    return None;
                }
                let ask = recipe.ask(self.workshop.markup(recipe, first), &view.book);
                let profit = (ask as f64 - cost).max(1.0);
                let taste = if recipe.group == favourite { 3.0 } else { 1.0 };
                let mut supply = 0.02 + self.supply(recipe).powi(2);
                if !recipe.obtainable(&view.bag, &view.book) {
                    supply *= if ordered { COMMISSIONED } else { RARELY };
                }
                let demand = recipe.demand(&view.book);
                Some((name.as_str(), taste * profit.sqrt() * supply * demand))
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
                    .filter(|order| order.tier == recipe.tier_of(key))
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
        self.reprice().await?;
        let mut wanted = BTreeMap::new();
        if let Some((name, _, since)) = self.workshop.project {
            let recipe = &RECIPES[name];
            let missing = recipe.missing(&self.client.view.bag);
            let waited = since.elapsed().as_secs_f64() / EAGER.as_secs_f64();
            let eager = OPENING + (1.0 - OPENING) * waited.min(1.0);
            let prices = recipe.bids(&missing, &self.client.view.book, eager);
            for (key, count) in missing {
                let tier = recipe.tier_of(key);
                wanted.insert(key, (tier, count.min(STACK), prices[key]));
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
            // One left from an earlier project may ask for another tier.
            let same = |(tier, ..): &(i32, i32, i64)| *tier == bid.tier;
            if !wanted.get(bid.key.as_str()).is_some_and(same) {
                self.cancel(bid.id).await?;
                continue;
            }
            let Some((_, count, price)) = wanted.remove(bid.key.as_str()) else {
                continue;
            };
            if (count, price) == (bid.count, bid.price) {
                continue;
            }
            let done = self
                .client
                .bag(AUCTION_EDIT, |body| {
                    body.i32(id).i32(price as i32).i32(count)
                })
                .await?;
            self.report("change a buy order", done);
            self.hesitate(1.0).await?;
        }
        for (key, (tier, count, price)) in wanted {
            let done = self.bid(key, tier, count, price).await?;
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
    use crate::wire::Item;

    fn book(rows: &[(&str, i32, i32, i64, bool, bool)]) -> BTreeMap<i64, Order> {
        rows.iter()
            .zip(1..)
            .map(|((key, tier, count, price, sell, mine), id)| {
                let order = Order {
                    id,
                    key: (*key).to_string(),
                    tier: *tier,
                    count: *count,
                    price: *price,
                    sell: *sell,
                    mine: *mine,
                };
                (id, order)
            })
            .collect()
    }

    #[test]
    fn knows_every_recipe() {
        // The best weapons need a shard from a boss.
        assert!(!RECIPES.contains_key("katana_t6"));
        for (name, recipe) in RECIPES.iter() {
            assert_eq!(*name, format!("{}_t{}", recipe.key, recipe.tier));
            assert!(is_gear(&recipe.key));
            assert!(first_offer(name) as f64 > usual_cost(&recipe.key, recipe.tier));
        }
        assert!(!is_gear("scavenged_wood") && !is_gear("green_spice"));
        assert_eq!(first_offer("relic_veyl_t6"), 0);
    }

    #[test]
    fn asks_more_than_the_materials_cost_and_matches_others() {
        let recipe = &RECIPES["mace_t1"];
        let empty = BTreeMap::new();
        let usual = recipe.ask(1.25, &empty);
        assert_eq!(usual, (recipe.usual() * 1.25) as i64);
        // Cheap wood makes a cheaper mace.
        let wood = book(&[("scavenged_wood", 1, 50, 2, true, false)]);
        assert!(recipe.ask(1.25, &wood) < usual);
        let one = |price, sell, mine| book(&[("mace", 1, 1, price, sell, mine)]);
        assert_eq!(recipe.ask(1.25, &one(usual - 5, true, false)), usual - 5);
        assert_eq!(recipe.ask(1.25, &one(usual - 5, true, true)), usual);
        // Never at a loss.
        assert!(recipe.ask(1.25, &one(3, true, false)) as f64 > recipe.usual());
        assert_eq!(recipe.ask(1.25, &one(3, false, false)), usual);
        assert_eq!(recipe.ask(1.25, &one(usual + 30, false, false)), usual + 30);
    }

    #[test]
    fn pays_what_the_last_unit_costs_within_limits() {
        let offers = book(&[
            ("ore_bar", 1, 9, 1, true, false),
            ("slag_metal", 1, 3, 6, true, false),
            ("slag_metal", 1, 3, 9, true, false),
            ("slag_metal", 1, 90, 30, true, false),
        ]);
        let price = |count| price_now("slag_metal", 1, count, offers.values());
        assert_eq!((price(3), price(5), price(20)), (6.0, 9.0, 30.0));
        assert_eq!(price(500), market::usual("slag_metal", 1));
        let wanted = BTreeMap::from([("slag_metal", 20)]);
        assert_eq!(
            RECIPES["mace_t1"].bids(&wanted, &offers, 1.0)["slag_metal"],
            12
        );
    }

    #[test]
    fn makes_what_is_wanted_and_not_yet_on_offer() {
        let tool = &RECIPES["pickaxe_t1"];
        let ring = &RECIPES["starling_ring_t2"];
        let none = BTreeMap::new();
        assert!(tool.demand(&none) > ring.demand(&none));
        let one = book(&[("starling_ring", 2, 1, 500, true, false)]);
        assert!(ring.demand(&one) < ring.demand(&none));
        let wanted = book(&[("starling_ring", 2, 1, 500, false, false)]);
        assert!(ring.demand(&wanted) > tool.demand(&wanted));
    }

    #[test]
    fn pays_well_for_an_ingredient_when_a_buyer_waits() {
        let recipe = &RECIPES["longsword_t2"];
        let wanted = BTreeMap::from([("longblade_spine", 1)]);
        let bid = |book: &BTreeMap<i64, Order>, eager| recipe.bids(&wanted, book, eager)["longblade_spine"];
        let none = BTreeMap::new();
        assert!(bid(&none, 1.0) as f64 >= market::special(2));
        let order = book(&[("longsword", 2, 1, 3000, false, false)]);
        assert!(bid(&order, 1.0) > 1500 && bid(&order, 1.0) < 3000);
        assert!(bid(&order, 0.75) < bid(&order, 1.0));
        // It still makes a profit and takes the order.
        assert!(recipe.cost_now(&order) * LOWEST < 3000.0);
        assert_eq!(recipe.ask(1.25, &order), 3000);
        // Somebody sells one for less.
        let mut both = order.clone();
        let sale = book(&[("longblade_spine", 2, 1, 130, true, false)]);
        both.insert(9, sale[&1].clone());
        assert_eq!(bid(&both, 0.75), 130);
        assert_eq!(ingredient("longsword", 2), Some("longblade_spine"));
        assert_eq!(ingredient("pickaxe", 1), None);
    }

    #[test]
    fn needs_a_special_ingredient_of_the_right_tier() {
        let ring = &RECIPES["starling_ring_t2"];
        let bag = Bag::default();
        assert_eq!(ring.missing(&bag)["starling_pinfeather"], 1);
        let offer = |tier, mine| book(&[("starling_pinfeather", tier, 1, 90, true, mine)]);
        assert!(ring.obtainable(&bag, &offer(2, false)));
        assert!(!ring.obtainable(&bag, &offer(3, false)));
        assert!(!ring.obtainable(&bag, &offer(2, true)));
        assert!(!ring.obtainable(&bag, &BTreeMap::new()));
        assert!(RECIPES["pickaxe_t1"].obtainable(&bag, &BTreeMap::new()));
    }

    #[test]
    fn sales_raise_the_price_of_the_kind() {
        let mut shop = Workshop::default();
        let recipe = &RECIPES["mace_t1"];
        let mine = book(&[("mace", 1, 1, 100, true, true)]);
        shop.take_stock(&mine, 1.2);
        assert_eq!((shop.shelf.len(), shop.markup(recipe, 1.2)), (1, 1.2));
        shop.take_stock(&BTreeMap::new(), 1.2);
        assert!(shop.shelf.is_empty() && shop.dusty().is_empty());
        assert!(shop.markup(recipe, 1.2) > 1.2);
        assert!(shop.markup(&RECIPES["waraxe_t1"], 1.2) > 1.2);
        assert_eq!(shop.markup(&RECIPES["mace_t2"], 1.2), 1.2);
        for _ in 0..90 {
            shop.learn("mace_t1", 0.9, 1.2);
        }
        assert_eq!(shop.markup(recipe, 1.2), LOWEST);
    }

    #[test]
    fn counts_what_is_missing() {
        let recipe = &RECIPES["mossbound_ring_t1"];
        let mut bag = Bag::default();
        assert_eq!(recipe.missing(&bag).values().sum::<i32>(), 10);
        let item = Item {
            uid: 1,
            key: "knowledge_dust".to_string(),
            tier: 1,
            count: 30,
        };
        bag.slots.insert("0".to_string(), item);
        assert_eq!(recipe.missing(&bag).values().sum::<i32>(), 5);
        assert!(!recipe.missing(&bag).contains_key("knowledge_dust"));
    }
}
