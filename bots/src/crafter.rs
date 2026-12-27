//! Crafting: pick something worth making, buy the materials on the auction
//! house, make it at the bench and sell it.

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
use crate::worker::{AUCTION_CREATE, AUCTION_EDIT, AUCTIONEER, Worker};

const BENCH: i32 = 102;
const CRAFT: u8 = 9;
const AUCTION_CANCEL: u8 = 19;

/// Unsold pieces at which a crafter stops making more.
const STOCK: usize = 4;
/// It wants at least this much more than the materials cost.
const MARGIN: f64 = 1.1;
/// Lowest price as a share of what the materials usually cost. The Black
/// Market pays less than this except in high demand, so players have little to
/// gain from buying here to sell there.
const LOWEST: f64 = 0.9;
/// Gold kept for food and rent, so to say.
const RESERVE: i64 = 20;
/// How long it tries to buy the materials for one piece.
const TRYING: Duration = Duration::from_secs(1200);
/// How long an idea that did not work out stays off the list.
const GAVE_UP: Duration = Duration::from_secs(1200);
/// Unsold pieces get cheaper after this long.
const STALE: Duration = Duration::from_secs(480);

#[derive(Debug, Deserialize)]
struct Recipe {
    key: String,
    tier: i32,
    group: String,
    cost: BTreeMap<String, i32>,
}

/// Best tier the blacksmith sells for a few gold. Nobody pays a crafter for
/// anything that is not better.
fn smith_tier(key: &str) -> i32 {
    match key {
        "longsword" | "mail_leggings" => 3,
        "arming_sword" | "pickaxe" | "woodcutting_axe" => 1,
        "loop_staff" | "s_staff" | "katana" | "scimitar" | "flail" | "mace" | "waraxe"
        | "trident" | "long_spear" | "scythe" | "round_shield" | "aspis" | "kite_shield"
        | "tower_shield" | "leather_helmet" | "mail_coif" | "plate_helmet" | "cloth_hood"
        | "leather_tunic" | "mail_hauberk" | "plate_chestplate" | "cloth_robe"
        | "leather_pants" | "plate_leggings" | "cloth_pants" | "leather_boots" | "mail_boots"
        | "plate_boots" | "cloth_shoes" => 2,
        _ => 0,
    }
}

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
        .filter(|(_, recipe)| {
            recipe.tier > smith_tier(&recipe.key)
                && recipe.cost.keys().all(|key| material_tier(key).is_some())
        })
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

/// A crafter's memory of its business.
#[derive(Default)]
pub struct Workshop {
    /// What it is making, and since when.
    project: Option<(&'static str, Instant)>,
    /// What it believes a piece sells for, compared to its usual cost.
    worth: BTreeMap<String, f64>,
    /// Pieces on sale, and since when at this price.
    stock: BTreeMap<String, (usize, Instant)>,
    /// Ideas that did not work out.
    dropped: BTreeMap<&'static str, Instant>,
}

impl Workshop {
    fn worth(&self, name: &str, greed: f64) -> f64 {
        self.worth.get(name).copied().unwrap_or(greed * MARGIN)
    }

    /// Learn from what sold since the last look.
    fn observe(&mut self, stock: BTreeMap<String, usize>, greed: f64) {
        for (name, (count, _)) in &self.stock {
            if stock.get(name).copied().unwrap_or(0) < *count {
                let worth = (self.worth(name, greed) * 1.08).min(3.0);
                self.worth.insert(name.clone(), worth);
            }
        }
        self.stock = stock
            .into_iter()
            .map(|(name, count)| {
                let since = self.stock.get(&name).map_or_else(Instant::now, |old| old.1);
                (name, (count, since))
            })
            .collect();
    }
}

/// The lowest price for a piece.
fn floor(usual: f64) -> i64 {
    (usual * LOWEST).ceil() as i64
}

impl Worker<'_> {
    /// Something it made and has not listed yet.
    pub fn merchandise(&self) -> Option<(String, Item)> {
        self.client
            .view
            .bag
            .carried()
            .find(|(_, item)| item.crafted)
            .map(|(slot, item)| (slot.clone(), item.clone()))
    }

    pub async fn craft(&mut self) -> Act<()> {
        self.check_stock();
        if let Some((slot, item)) = self.merchandise() {
            return self.offer(slot, item).await;
        }
        if self
            .workshop
            .stock
            .values()
            .any(|(_, at)| at.elapsed() > STALE)
        {
            return self.lower_prices().await;
        }
        let Some((name, since)) = self.workshop.project else {
            return self.choose_project().await;
        };
        let recipe = &RECIPES[name];
        if recipe.missing(&self.client.view.bag).is_empty() {
            return self.make(name).await;
        }
        if since.elapsed() > TRYING {
            self.say(format!("found no materials for {}", a(&recipe.key)));
            self.workshop.dropped.insert(name, Instant::now());
            self.workshop.project = None;
        }
        self.shop_for_materials().await
    }

    fn check_stock(&mut self) {
        let mut stock = BTreeMap::new();
        for order in self
            .client
            .view
            .book
            .values()
            .filter(|order| is_stock(order))
        {
            *stock
                .entry(format!("{}_t{}", order.key, order.tier))
                .or_insert(0) += 1;
        }
        self.workshop.observe(stock, self.persona.greed);
    }

    async fn choose_project(&mut self) -> Act<()> {
        let mut orders = self.client.view.book.values();
        if orders.any(|order| order.mine && !order.sell) {
            // Left over from before a restart, and holding on to its gold.
            self.say("withdrawing old buy orders");
            return self.shop_for_materials().await;
        }
        self.workshop.dropped.retain(|_, at| at.elapsed() < GAVE_UP);
        let on_sale: usize = self.workshop.stock.values().map(|(count, _)| count).sum();
        if on_sale >= STOCK {
            self.say(format!("waiting for customers, {on_sale} pieces on sale"));
            return self.rest(60.0).await;
        }
        let gold = (self.client.view.bag.gold - RESERVE) as f64;
        let groups: Vec<&str> = {
            let mut groups: Vec<_> = RECIPES.values().map(|it| it.group.as_str()).collect();
            groups.sort_unstable();
            groups.dedup();
            groups
        };
        let favourite = groups[(self.persona.taste >> 24) as usize % groups.len()];
        let ideas: Vec<(&'static str, f64)> = RECIPES
            .iter()
            .filter(|(name, _)| {
                !self.workshop.stock.contains_key(*name)
                    && !self.workshop.dropped.contains_key(name.as_str())
            })
            .filter(|(name, recipe)| {
                let missing = recipe.missing(&self.client.view.bag);
                let short = cost(missing.into_iter()) / recipe.usual();
                self.budget(name, recipe) * short <= gold
            })
            .map(|(name, recipe)| {
                let taste = if recipe.group == favourite { 6.0 } else { 1.0 };
                // Better pieces earn more for the same walk to the bench, but
                // only if the materials can be had.
                let quality = f64::from(recipe.tier * recipe.tier);
                let supply = 0.1 + self.supply(recipe);
                (name.as_str(), taste * quality * supply)
            })
            .collect();
        let idea = ideas
            .choose_weighted(&mut self.random, |(_, odds)| *odds)
            .ok()
            .map(|(name, _)| *name);
        let Some(name) = idea else {
            self.say("cannot afford materials, waiting for customers");
            return self.rest(60.0).await;
        };
        self.say(format!("wants to make {}", a(&RECIPES[name].key)));
        self.workshop.project = Some((name, Instant::now()));
        self.hesitate(3.0).await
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

    /// The most it spends on the materials of a piece.
    fn budget(&self, name: &str, recipe: &Recipe) -> f64 {
        recipe.usual() * self.workshop.worth(name, self.persona.greed) / MARGIN
    }

    /// Put out one buy order per missing material and withdraw old ones. The
    /// auction house fills them at once from cheaper offers.
    async fn shop_for_materials(&mut self) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        let mut wanted = BTreeMap::new();
        if let Some((name, _)) = self.workshop.project {
            let recipe = &RECIPES[name];
            let share = self.budget(name, recipe) / recipe.usual();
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
        let Some((name, _)) = self.workshop.project else {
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

    fn price(&self, key: &str, tier: i32) -> i64 {
        let name = format!("{key}_t{tier}");
        // Loot it did not make itself has no recipe here.
        let usual = RECIPES.get(&name).map_or(100.0, Recipe::usual);
        let ask = (usual * self.workshop.worth(&name, self.persona.greed)).round() as i64;
        self.client
            .view
            .book
            .values()
            .filter(|it| it.sell && !it.mine && it.key == key && it.tier == tier)
            .map(|order| order.price)
            .fold(ask, i64::min)
            .max(floor(usual))
    }

    async fn offer(&mut self, slot: String, item: Item) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        let price = self.price(&item.key, item.tier);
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
        match done {
            Ok(()) => self.say(format!("offers {} for {price}", a(&item.key))),
            Err(message) => {
                self.say(format!("could not list {}: {message}", item.key));
                self.rest(30.0).await?;
            }
        }
        self.hesitate(1.5).await
    }

    /// Make pieces that nobody bought a little cheaper.
    async fn lower_prices(&mut self) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        let stale: Vec<String> = self
            .workshop
            .stock
            .iter()
            .filter(|(_, (_, at))| at.elapsed() > STALE)
            .map(|(name, _)| name.clone())
            .collect();
        for name in stale {
            let worth = self.workshop.worth(&name, self.persona.greed) * 0.93;
            self.workshop.worth.insert(name.clone(), worth.max(LOWEST));
            if let Some((_, since)) = self.workshop.stock.get_mut(&name) {
                *since = Instant::now();
            }
            let orders: Vec<Order> = self
                .client
                .view
                .book
                .values()
                .filter(|it| is_stock(it) && format!("{}_t{}", it.key, it.tier) == name)
                .cloned()
                .collect();
            for order in orders {
                let price = self.price(&order.key, order.tier);
                if price == order.price {
                    continue;
                }
                let id = order.id as i32;
                let done = self
                    .client
                    .bag(AUCTION_EDIT, |body| body.i32(id).i32(price as i32).i32(1))
                    .await?;
                self.report("change a price", done);
                self.hesitate(1.2).await?;
            }
        }
        Ok(())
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
    fn makes_only_what_the_smith_does_not_sell() {
        assert!(RECIPES.contains_key("mossbound_ring_t1"));
        assert!(RECIPES.contains_key("katana_t3"));
        assert!(!RECIPES.contains_key("katana_t2"));
        assert!(!RECIPES.contains_key("longsword_t3"));
        // The best weapons need a shard from a boss.
        assert!(!RECIPES.contains_key("katana_t6"));
        for (name, recipe) in RECIPES.iter() {
            assert_eq!(*name, format!("{}_t{}", recipe.key, recipe.tier));
            assert!(recipe.usual() > 50.0);
        }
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

    #[test]
    fn a_sale_raises_what_it_expects_next_time() {
        let mut shop = Workshop::default();
        let on_sale = |count| BTreeMap::from([("cape_t2".to_string(), count)]);
        shop.observe(on_sale(2), 1.0);
        let before = shop.worth("cape_t2", 1.0);
        shop.observe(on_sale(2), 1.0);
        assert_eq!(shop.worth("cape_t2", 1.0), before);
        shop.observe(on_sale(1), 1.0);
        assert!(shop.worth("cape_t2", 1.0) > before);
        shop.observe(BTreeMap::new(), 1.0);
        assert!(shop.stock.is_empty());
    }
}
