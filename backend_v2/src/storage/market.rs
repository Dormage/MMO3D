//! The Black Market buys any amount of every piece of gear. An item nobody
//! brings gets dearer day by day, and every sale makes it cheaper, so prices
//! settle where supply and demand meet. What it can spend in all depends on how
//! much people play. `elastic` holds the arithmetic. All of it follows from the
//! last recorded state, so no polling task or periodic writes are needed.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::Path;
use std::sync::Arc;

use anyhow::{Context, bail};
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params};
use serde::{Deserialize, Serialize};

use crate::clock;
use crate::storage::elastic::{
    FULLEST, GATHERED_PER_HOUR, Price, Purse, Rule, Tuning, USUAL_PLAYERS,
};
use crate::storage::item_history;
use crate::storage::store::Store;

/// `data/black_market.json`.
#[derive(Debug, Clone, Deserialize)]
struct Rules {
    tuning: Tuning,
    /// What a refined material is worth, to tell what gear costs to make.
    materials: BTreeMap<String, f64>,
    /// The same for an ingredient only monsters and chests drop, by tier.
    special: Vec<f64>,
    rules: BTreeMap<String, Rule>,
}

#[derive(Debug, Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct MarketType {
    pub key: String,
    pub tier: i64,
    pub group: String,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Sale {
    #[serde(rename = "type")]
    pub market_type: MarketType,
    pub uuid: String,
    pub price: i64,
    /// Monster loot and gifts from an admin have no item history yet. The sale
    /// starts one.
    pub unrecorded: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Offer {
    pub market_type: MarketType,
    pub price: i64,
    /// How many more can be sold before it is worth less than usual.
    pub wanted: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Prize {
    pub uuid: String,
    pub key: String,
    pub tier: i64,
    pub maker: String,
}

/// What an offer depended on, kept with each recorded state so that the charts
/// can draw it again.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct Policy {
    pricing: Pricing,
    cost: f64,
    sales: f64,
}

/// Everything about the market as a whole that an offer depends on.
struct Mood {
    now: i64,
    tuning: Tuning,
    purse: Purse,
    settings: BTreeMap<String, Pricing>,
}

impl Mood {
    fn pricing(&self, market_type: &MarketType) -> anyhow::Result<&Pricing> {
        self.settings
            .get(&format!("{}{}", market_type.group, market_type.tier))
            .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))
    }

    fn scale(&self) -> f64 {
        self.tuning.scale(self.purse.players)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Sample {
    pub at: i64,
    pub offer: i64,
    pub stock: i64,
    /// Percent of the start price a full purse would pay.
    pub demand: f64,
    /// Gold in the purse.
    pub purse: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Payment {
    pub at: i64,
    pub gold: i64,
    pub market_gold: i64,
    pub sales: i64,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Trends {
    pub start: i64,
    pub end: i64,
    pub interval: i64,
    pub samples: Vec<Sample>,
    pub payments: Vec<Payment>,
}

/// The rule for one group and tier with its place in the settings.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Pricing {
    pub group: String,
    pub tier: i64,
    pub rule: Rule,
    pub revision: i64,
}

/// A change to the market as a whole.
#[derive(Debug, Clone, PartialEq)]
pub struct TuningChange {
    pub tuning: Tuning,
    /// Put this much gold into the purse, instead of what is in it.
    pub gold: Option<f64>,
    /// Pay without looking at the purse.
    pub endless: bool,
    pub revision: i64,
}

/// The purse as the dashboard shows it.
#[derive(Debug, Clone, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PurseView {
    pub income: f64,
    pub demand: f64,
    pub revision: i64,
    pub gold: f64,
    pub full: f64,
    /// Offers are multiplied by this.
    pub fill: f64,
    pub endless: bool,
    pub players: f64,
    pub usual_players: f64,
    pub paid_day: i64,
}

impl Pricing {
    pub fn key(&self) -> String {
        format!("{}{}", self.group, self.tier)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Quote {
    #[serde(rename = "type")]
    pub market_type: MarketType,
    pub offer: i64,
    pub stock: i64,
    pub cost: f64,
    /// Percent of the start price a full purse would pay.
    pub demand: f64,
    pub wanted: i32,
    /// Sales per day that hold the price at the moment.
    pub daily_sales: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Listing {
    pub uuid: String,
    pub key: String,
    pub tier: i64,
    pub maker: String,
    pub paid: Option<i64>,
    pub changed: i64,
    pub pooled: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Dashboard {
    pub prices: Vec<Quote>,
    pub items: Vec<Listing>,
    pub more: bool,
    pub paid: i64,
    pub settings: Vec<Pricing>,
    pub purse: PurseView,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Event {
    pub sequence: i64,
    pub time: i64,
    pub reason: String,
    pub character: Option<i64>,
    pub username: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct History {
    pub uuid: String,
    pub key: String,
    pub tier: i64,
    pub maker: String,
    pub owner: Option<i64>,
    pub pooled: bool,
    pub events: Vec<Event>,
}

pub struct BlackMarket {
    rules: BTreeMap<String, Rule>,
    tuning: Tuning,
    /// What the materials of each item are worth.
    costs: HashMap<(String, i64), f64>,
    store: Arc<Store>,
}

#[derive(Deserialize)]
struct Recipe {
    key: String,
    tier: i64,
    cost: BTreeMap<String, f64>,
}

impl BlackMarket {
    /// The recipes are read from `crafting.json` next to the rules.
    pub fn load(store: Arc<Store>, rules_path: &Path) -> anyhow::Result<Self> {
        let read = |path: &Path| {
            std::fs::read_to_string(path).with_context(|| format!("reading {}", path.display()))
        };
        let file: Rules = serde_json::from_str(&read(rules_path)?)
            .with_context(|| format!("parsing {}", rules_path.display()))?;
        file.tuning.check().map_err(anyhow::Error::msg)?;
        for (name, rule) in &file.rules {
            rule.check()
                .map_err(|error| anyhow::anyhow!("Black Market rule {name}: {error}"))?;
        }
        let recipes_path = rules_path.with_file_name("crafting.json");
        let recipes: BTreeMap<String, Recipe> = serde_json::from_str(&read(&recipes_path)?)
            .with_context(|| format!("parsing {}", recipes_path.display()))?;
        let mut costs = HashMap::new();
        for recipe in recipes.into_values() {
            let mut cost = 0.0;
            for (material, count) in &recipe.cost {
                let special = || file.special.get(recipe.tier as usize - 1);
                let gold = file
                    .materials
                    .get(material)
                    .or_else(special)
                    .with_context(|| {
                        format!("{material} has no price in {}", rules_path.display())
                    })?;
                cost += gold * count;
            }
            costs.insert((recipe.key, recipe.tier), cost);
        }
        Ok(Self {
            rules: file.rules,
            tuning: file.tuning,
            costs,
            store,
        })
    }

    /// What the materials of an item are worth.
    fn cost(&self, market_type: &MarketType) -> f64 {
        let key = (market_type.key.clone(), market_type.tier);
        if let Some(cost) = self.costs.get(&key) {
            return *cost;
        }
        let tier: Vec<f64> = self
            .costs
            .iter()
            .filter(|((_, tier), _)| *tier == market_type.tier)
            .map(|(_, cost)| *cost)
            .collect();
        tier.iter().sum::<f64>() / tier.len().max(1) as f64
    }

    fn settings(&self, connection: &Connection) -> anyhow::Result<BTreeMap<String, Pricing>> {
        let mut result = BTreeMap::new();
        for (key, rule) in &self.rules {
            let Some((index, tier_char)) = key.char_indices().last() else {
                continue;
            };
            let pricing = Pricing {
                group: key[..index].to_string(),
                tier: tier_char.to_digit(10).map(i64::from).unwrap_or(-1),
                rule: rule.clone(),
                revision: 0,
            };
            result.insert(pricing.key(), pricing);
        }
        let mut statement = connection.prepare_cached(
            "SELECT category,tier,start,lowest,highest,daily_sales,daily_rise,revision
             FROM market_rules",
        )?;
        let rows = statement.query_map([], |row| {
            Ok(Pricing {
                group: row.get(0)?,
                tier: row.get(1)?,
                rule: Rule {
                    start: row.get(2)?,
                    lowest: row.get(3)?,
                    highest: row.get(4)?,
                    daily_sales: row.get(5)?,
                    daily_rise: row.get(6)?,
                },
                revision: row.get(7)?,
            })
        })?;
        for row in rows {
            let pricing = row?;
            result.insert(pricing.key(), pricing);
        }
        Ok(result)
    }

    /// The tuning in use and how often it was changed.
    fn tuning(&self, connection: &Connection) -> anyhow::Result<(Tuning, i64)> {
        let saved = connection
            .prepare_cached("SELECT income,demand,revision FROM market_tuning")?
            .query_row([], |row| {
                let tuning = Tuning {
                    income: row.get(0)?,
                    demand: row.get(1)?,
                };
                Ok((tuning, row.get(2)?))
            })
            .optional()?;
        Ok(saved.unwrap_or((self.tuning, 0)))
    }

    /// The purse now. A new one is full, and knows from the farmed resources
    /// how many played in the last day.
    fn purse(connection: &Connection, now: i64) -> anyhow::Result<Purse> {
        let saved = connection
            .prepare_cached(
                "SELECT fill,players,updated_ms,endless FROM market_purse
                 ORDER BY at_ms DESC LIMIT 1",
            )?
            .query_row([], |row| {
                Ok(Purse {
                    fill: row.get(0)?,
                    players: row.get(1)?,
                    updated: row.get(2)?,
                    endless: row.get(3)?,
                })
            })
            .optional()?;
        if let Some(purse) = saved {
            return Ok(purse.at(now));
        }
        let farmed: f64 = connection.query_row(
            "SELECT total(farmed) FROM resource_flow WHERE at_ms>?1",
            [now - DAY_MS],
            |row| row.get(0),
        )?;
        Ok(Purse {
            fill: 1.0,
            players: farmed / GATHERED_PER_HOUR / 24.0,
            updated: now,
            endless: false,
        })
    }

    /// One row per five minutes. The last one is the purse, the others are its
    /// history.
    fn save_purse(connection: &Connection, purse: &Purse) -> anyhow::Result<()> {
        connection.execute(
            "INSERT OR REPLACE INTO market_purse(at_ms,fill,players,updated_ms,endless)
             VALUES(?1,?2,?3,?4,?5)",
            params![
                purse.updated - purse.updated.rem_euclid(BUCKET_MS),
                purse.fill,
                purse.players,
                purse.updated,
                purse.endless
            ],
        )?;
        Ok(())
    }

    fn mood(&self, connection: &Connection) -> anyhow::Result<Mood> {
        let now = clock::now_ms();
        let purse = Self::purse(connection, now)?;
        Ok(Mood {
            // The clock may have been set back. Prices never go back in time.
            now: now.max(purse.updated),
            tuning: self.tuning(connection)?.0,
            purse,
            settings: self.settings(connection)?,
        })
    }

    /// Players gathered materials. That is what fills the purse.
    pub fn earn(&self, gathered: i64) -> anyhow::Result<()> {
        if gathered <= 0 {
            return Ok(());
        }
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let now = clock::now_ms();
        let (tuning, _) = self.tuning(&transaction)?;
        let purse = Self::purse(&transaction, now)?.work(gathered as f64, now, &tuning);
        Self::save_purse(&transaction, &purse)?;
        transaction.commit()?;
        Ok(())
    }

    /// Save the price of an item as it is now.
    fn save_price(
        connection: &Connection,
        market_type: &MarketType,
        price: &Price,
    ) -> anyhow::Result<()> {
        connection
            .prepare_cached(
                "INSERT OR REPLACE INTO market_price(item_key,tier,level,glut,sales,updated_ms)
                 VALUES(?1,?2,?3,?4,?5,?6)",
            )?
            .execute(params![
                market_type.key,
                market_type.tier,
                price.level,
                price.glut,
                price.sales,
                price.updated
            ])?;
        Ok(())
    }

    /// Add the current state of an item to its history.
    fn record(
        &self,
        connection: &Connection,
        market_type: &MarketType,
        pricing: &Pricing,
        price: &Price,
        paid: i64,
    ) -> anyhow::Result<()> {
        connection
            .prepare_cached(
                "INSERT INTO market_series(item_key,tier,category,at_ms,stock,unmet,multiplier,updated_ms,policy,paid)
                 VALUES(?1,?2,?3,?4,(SELECT count(*) FROM market_pool WHERE item_key=?1 AND tier=?2),
                        ?5,?6,?4,?7,?8)",
            )?
            .execute(params![
                market_type.key,
                market_type.tier,
                market_type.group,
                price.updated,
                price.glut,
                price.level,
                self.policy(market_type, pricing, price)?,
                paid
            ])?;
        Ok(())
    }

    fn policy(
        &self,
        market_type: &MarketType,
        pricing: &Pricing,
        price: &Price,
    ) -> anyhow::Result<String> {
        Ok(serde_json::to_string(&Policy {
            pricing: pricing.clone(),
            cost: self.cost(market_type),
            sales: price.sales,
        })?)
    }

    fn collect_types<F>(
        connection: &Connection,
        recipes: &[MarketType],
        resolve: &F,
    ) -> anyhow::Result<Vec<MarketType>>
    where
        F: Fn(&str, i64) -> MarketType,
    {
        let mut types = Vec::new();
        let mut seen = HashSet::new();
        for recipe in recipes {
            push_unique(&mut types, &mut seen, recipe.clone());
        }
        let mut statement = connection.prepare("SELECT item_key,tier FROM market_price")?;
        let rows = statement.query_map([], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, i64>(1)?))
        })?;
        let pairs = rows.collect::<Result<Vec<_>, _>>()?;
        for (key, tier) in pairs {
            push_unique(&mut types, &mut seen, resolve(&key, tier));
        }
        Ok(types)
    }

    pub fn start_tracking<F>(&self, recipes: &[MarketType], resolve: F) -> anyhow::Result<()>
    where
        F: Fn(&str, i64) -> MarketType,
    {
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let types = Self::collect_types(&transaction, recipes, &resolve)?;
        let mood = self.mood(&transaction)?;
        let mut latest = transaction.prepare(
            "SELECT policy FROM market_series WHERE item_key=?1 AND tier=?2
             ORDER BY at_ms DESC,id DESC LIMIT 1",
        )?;
        for market_type in &types {
            let pricing = mood.pricing(market_type)?;
            let (price, _) = self.price(&transaction, market_type, &mood)?;
            let policy = self.policy(market_type, pricing, &price)?;
            let previous: Option<String> = latest
                .query_row(params![market_type.key, market_type.tier], |row| row.get(0))
                .optional()?;
            if previous.as_deref() == Some(policy.as_str()) {
                continue;
            }
            // Without this row an item nobody ever sold could not get dearer.
            Self::save_price(&transaction, market_type, &price)?;
            self.record(&transaction, market_type, pricing, &price, 0)?;
        }
        drop(latest);
        transaction.commit()?;
        Ok(())
    }

    pub fn trends(&self, key: &str, tier: i64, hours: i64) -> anyhow::Result<Trends> {
        if !matches!(hours, 1 | 24 | 168 | 720) {
            bail!("Invalid time range");
        }
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let mood = self.mood(&transaction)?;
        let end = mood.now;
        let start = end - hours * 3_600_000;
        let interval = hours * 3_600_000 / 60;
        let mut samples = Vec::new();
        let mut payments = Vec::new();

        let rows = {
            let mut statement = transaction.prepare(
                "SELECT at_ms,stock,unmet,multiplier,policy FROM market_series
                 WHERE item_key=?1 AND tier=?2 AND at_ms<=?4
                 AND at_ms>=coalesce((SELECT max(at_ms) FROM market_series
                     WHERE item_key=?1 AND tier=?2 AND at_ms<?3),?3)
                 ORDER BY at_ms,id",
            )?;
            let rows = statement.query_map(params![key, tier, start, end], |row| {
                Ok((
                    row.get::<_, i64>(0)?,
                    row.get::<_, i64>(1)?,
                    row.get::<_, f64>(2)?,
                    row.get::<_, f64>(3)?,
                    row.get::<_, String>(4)?,
                ))
            })?;
            rows.collect::<Result<Vec<_>, _>>()?
        };

        let purses = Self::purses(&transaction, start, end)?;
        let sample = |state: &State, at: i64| state.sample(at, &purses, &mood.tuning);
        let mut state: Option<State> = None;
        let mut next = start;
        let mut step = interval;
        for (at, stock, glut, level, json) in rows {
            // Before the prices became elastic this column held other rules.
            let Ok(policy) = serde_json::from_str::<Policy>(&json) else {
                continue;
            };
            if state.is_none() {
                step = ((end - start.max(at)) / 120).max(1);
            }
            if let Some(current) = &state {
                while next < at {
                    samples.push(sample(current, next));
                    next += step;
                }
                if at >= start {
                    samples.push(sample(current, at));
                }
            }
            let current = State {
                stock,
                price: Price {
                    level,
                    glut,
                    sales: policy.sales,
                    updated: at,
                },
                policy,
            };
            if at >= start {
                samples.push(sample(&current, at));
                if next <= at {
                    next = at + step;
                }
            }
            state = Some(current);
        }
        let Some(state) = state else {
            bail!("No recorded history for this item.");
        };
        next = next.max(state.price.updated);
        while next < end {
            samples.push(sample(&state, next));
            next += step;
        }
        samples.push(sample(&state, end));

        let mut statement = transaction.prepare(
            "SELECT min(59,(at_ms-?1)/?2) AS bucket,
                    sum(CASE WHEN item_key=?3 AND tier=?4 THEN paid ELSE 0 END),sum(paid),
                    sum(CASE WHEN item_key=?3 AND tier=?4 THEN 1 ELSE 0 END)
             FROM market_series WHERE paid>0 AND at_ms BETWEEN ?1 AND ?5 GROUP BY bucket ORDER BY bucket",
        )?;
        let rows = statement.query_map(params![start, interval, key, tier, end], |row| {
            Ok((
                row.get::<_, i64>(0)?,
                row.get::<_, i64>(1)?,
                row.get::<_, i64>(2)?,
                row.get::<_, i64>(3)?,
            ))
        })?;
        for row in rows {
            let (bucket, gold, market_gold, sales) = row?;
            payments.push(Payment {
                at: start + bucket * interval,
                gold,
                market_gold,
                sales,
            });
        }
        drop(statement);
        Ok(Trends {
            start,
            end,
            interval,
            samples,
            payments,
        })
    }

    /// The purse over time, starting with the one in use at `start`.
    fn purses(connection: &Connection, start: i64, end: i64) -> anyhow::Result<Vec<Purse>> {
        let mut statement = connection.prepare(
            "SELECT fill,players,updated_ms,endless FROM market_purse
             WHERE at_ms<=?2 AND at_ms>=coalesce((SELECT max(at_ms) FROM market_purse
                 WHERE at_ms<?1),?1) ORDER BY at_ms",
        )?;
        let rows = statement.query_map(params![start, end], |row| {
            Ok(Purse {
                fill: row.get(0)?,
                players: row.get(1)?,
                updated: row.get(2)?,
                endless: row.get(3)?,
            })
        })?;
        let mut purses = rows.collect::<Result<Vec<_>, _>>()?;
        if purses.is_empty() {
            purses.push(Self::purse(connection, end)?);
        }
        Ok(purses)
    }

    pub fn configure<F>(&self, pricing: &Pricing, resolve: F) -> anyhow::Result<()>
    where
        F: Fn(&str, i64) -> MarketType,
    {
        if !(1..=6).contains(&pricing.tier) || !self.rules.contains_key(&pricing.key()) {
            bail!("Unknown equipment group or tier.");
        }
        pricing.rule.check().map_err(anyhow::Error::msg)?;
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let mood = self.mood(&transaction)?;
        let old = mood
            .settings
            .get(&pricing.key())
            .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
        if pricing.revision != old.revision {
            bail!("This rule changed. Reload the rule before saving.");
        }
        let current = Pricing {
            revision: pricing.revision + 1,
            ..pricing.clone()
        };
        let rule = &current.rule;
        transaction.execute(
            "INSERT OR REPLACE INTO market_rules
             (category,tier,start,lowest,highest,daily_sales,daily_rise,revision)
             VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",
            params![
                current.group,
                current.tier,
                rule.start,
                rule.lowest,
                rule.highest,
                rule.daily_sales,
                rule.daily_rise,
                current.revision
            ],
        )?;
        let keys = {
            let mut statement =
                transaction.prepare("SELECT item_key FROM market_price WHERE tier=?1")?;
            let rows = statement.query_map([current.tier], |row| row.get::<_, String>(0))?;
            rows.collect::<Result<Vec<_>, _>>()?
        };
        for key in keys {
            let market_type = resolve(&key, current.tier);
            if market_type.group != current.group {
                continue;
            }
            // It rose by the old rule until now, and goes on with the new one.
            let (price, stock) = self.price(&transaction, &market_type, &mood)?;
            let price = Price {
                sales: rule.daily_sales * mood.scale(),
                ..price.at(rule, stock, mood.now)
            };
            Self::save_price(&transaction, &market_type, &price)?;
            self.record(&transaction, &market_type, &current, &price, 0)?;
        }
        transaction.commit()?;
        Ok(())
    }

    /// Change the income of the purse, the demand for everything, or what is in
    /// the purse.
    pub fn tune(&self, change: &TuningChange) -> anyhow::Result<()> {
        change.tuning.check().map_err(anyhow::Error::msg)?;
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let (_, revision) = self.tuning(&transaction)?;
        if revision != change.revision {
            bail!("The purse settings changed. Reload them before saving.");
        }
        transaction.execute(
            "INSERT OR REPLACE INTO market_tuning(id,income,demand,revision) VALUES(1,?1,?2,?3)",
            params![change.tuning.income, change.tuning.demand, revision + 1],
        )?;
        let mut purse = Self::purse(&transaction, clock::now_ms())?;
        if let Some(gold) = change.gold {
            let most = purse.full(&change.tuning) * FULLEST;
            if !(0.0..=most).contains(&gold) {
                bail!("The purse holds from 0 to {} gold.", most.floor());
            }
            purse.fill = gold / purse.full(&change.tuning);
        }
        purse.endless = change.endless;
        Self::save_purse(&transaction, &purse)?;
        transaction.commit()?;
        Ok(())
    }

    /// The price of an item now, and how many are in stock.
    fn price(
        &self,
        connection: &Connection,
        market_type: &MarketType,
        mood: &Mood,
    ) -> anyhow::Result<(Price, i64)> {
        let rule = &mood.pricing(market_type)?.rule;
        let row: Option<(Price, i64)> = connection
            .prepare_cached(
                "SELECT level,glut,sales,updated_ms,
                        (SELECT count(*) FROM market_pool WHERE item_key=?1 AND tier=?2)
                 FROM market_price WHERE item_key=?1 AND tier=?2",
            )?
            .query_row(params![market_type.key, market_type.tier], |row| {
                let price = Price {
                    level: row.get(0)?,
                    glut: row.get(1)?,
                    sales: row.get(2)?,
                    updated: row.get(3)?,
                };
                Ok((price, row.get(4)?))
            })
            .optional()?;
        let (price, stock) = row.unwrap_or((Price::new(rule, mood.scale(), mood.now), 0));
        Ok((price.at(rule, stock, mood.now), stock))
    }

    pub fn quotes(
        &self,
        slots: &BTreeMap<String, MarketType>,
    ) -> anyhow::Result<BTreeMap<String, i64>> {
        let offers = self.offers(slots.values().cloned().collect())?;
        let prices = offers.into_iter().map(|offer| offer.price);
        Ok(slots.keys().cloned().zip(prices).collect())
    }

    /// What the dealer pays for each of these right now, and how many more it
    /// takes before they are worth less than usual.
    pub fn offers(&self, types: Vec<MarketType>) -> anyhow::Result<Vec<Offer>> {
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let mood = self.mood(&transaction)?;
        types
            .into_iter()
            .map(|market_type| {
                let rule = &mood.pricing(&market_type)?.rule;
                let (price, _) = self.price(&transaction, &market_type, &mood)?;
                Ok(Offer {
                    price: price.offer(self.cost(&market_type), rule, &mood.purse, &mood.tuning),
                    wanted: price.wanted(rule, mood.scale()),
                    market_type,
                })
            })
            .collect()
    }

    /// Buy an item for the price the player saw. Waiting never lowers an offer,
    /// only sales do, so a lower one means that somebody was faster.
    pub fn accept(&self, connection: &Connection, sale: &Sale, seller: i64) -> anyhow::Result<()> {
        let market_type = &sale.market_type;
        let mood = self.mood(connection)?;
        let now = mood.now;
        let pricing = mood.pricing(market_type)?;
        let rule = &pricing.rule;
        let (price, _) = self.price(connection, market_type, &mood)?;
        let offer = price.offer(self.cost(market_type), rule, &mood.purse, &mood.tuning);
        if sale.price < 1 || sale.price > offer {
            bail!(OFFER_CHANGED);
        }
        if sale.unrecorded {
            connection.execute(
                "INSERT INTO item_instances
                 (id,item_key,tier,creator_character_id,crafted_by,owner_id,created_ms)
                 VALUES(?1,?2,?3,?4,'Unknown',NULL,?5)",
                params![sale.uuid, market_type.key, market_type.tier, seller, now],
            )?;
            item_history::log(connection, &sale.uuid, None, "black_market_sale", now)?;
        }
        let changed = connection.execute(
            "INSERT INTO market_pool SELECT id,item_key,tier,?1,?2 FROM item_instances
             WHERE id=?3 AND item_key=?4 AND tier=?5 AND owner_id IS NULL",
            params![
                sale.price,
                now,
                sale.uuid,
                market_type.key,
                market_type.tier
            ],
        )?;
        if changed != 1 {
            bail!("Missing market item");
        }
        let price = price.sell(rule, mood.scale());
        Self::save_price(connection, market_type, &price)?;
        self.record(connection, market_type, pricing, &price, sale.price)?;
        Self::save_purse(connection, &mood.purse.pay(sale.price, now, &mood.tuning))?;
        Ok(())
    }

    pub fn dashboard<F>(
        &self,
        recipes: &[MarketType],
        resolve: F,
        all: bool,
        search: &str,
        offset: i64,
    ) -> anyhow::Result<Dashboard>
    where
        F: Fn(&str, i64) -> MarketType,
    {
        if offset < 0 || search.encode_utf16().count() > 100 {
            bail!("Invalid market filter");
        }
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let types = Self::collect_types(&transaction, recipes, &resolve)?;
        let mood = self.mood(&transaction)?;
        let mut prices = Vec::new();
        for market_type in &types {
            let rule = &mood.pricing(market_type)?.rule;
            let (price, stock) = self.price(&transaction, market_type, &mood)?;
            let cost = self.cost(market_type);
            prices.push(Quote {
                market_type: market_type.clone(),
                offer: price.offer(cost, rule, &mood.purse, &mood.tuning),
                stock,
                cost,
                demand: price.demand() * 100.0,
                wanted: price.wanted(rule, mood.scale()),
                daily_sales: rule.daily_sales * mood.scale(),
            });
        }
        let paid_day: i64 = transaction.query_row(
            "SELECT coalesce(sum(paid),0) FROM market_series WHERE paid>0 AND at_ms>?1",
            [mood.now - DAY_MS],
            |row| row.get(0),
        )?;
        let purse = PurseView {
            income: mood.tuning.income,
            demand: mood.tuning.demand,
            revision: self.tuning(&transaction)?.1,
            gold: mood.purse.gold(&mood.tuning),
            full: mood.purse.full(&mood.tuning),
            fill: mood.purse.fill,
            endless: mood.purse.endless,
            players: mood.purse.players,
            usual_players: USUAL_PLAYERS,
            paid_day,
        };
        let paid: i64 =
            transaction.query_row("SELECT coalesce(sum(paid),0) FROM market_pool", [], |row| {
                row.get(0)
            })?;
        let source = if all {
            "FROM item_instances i LEFT JOIN market_pool p ON p.instance_id=i.id
             WHERE (p.instance_id IS NOT NULL OR EXISTS(
                 SELECT 1 FROM item_ownership h WHERE h.instance_id=i.id AND h.reason IN ('boss_loot','chest_opened')))"
        } else {
            " FROM market_pool p JOIN item_instances i ON i.id=p.instance_id WHERE 1=1 "
        };
        let sql = format!(
            "SELECT i.id,i.item_key,i.tier,i.crafted_by,p.paid,
                    coalesce(p.sold_ms,(SELECT max(changed_ms) FROM item_ownership h
                       WHERE h.instance_id=i.id AND h.reason IN ('boss_loot','chest_opened'))) AS changed
             {source}
             AND instr(lower(i.id||' '||replace(i.item_key,'_',' ')||' t'||i.tier||' '||i.crafted_by),lower(?1))>0
             ORDER BY changed DESC,i.id LIMIT 51 OFFSET ?2"
        );
        let search = search.trim().replace('_', " ");
        let mut statement = transaction.prepare(&sql)?;
        let mut items = Vec::new();
        let mut rows = statement.query(params![search, offset])?;
        while let Some(row) = rows.next()? {
            let paid: Option<i64> = row.get(4)?;
            let changed: i64 = row.get::<_, Option<i64>>(5)?.unwrap_or(0);
            items.push(Listing {
                uuid: row.get(0)?,
                key: row.get(1)?,
                tier: row.get(2)?,
                maker: row.get(3)?,
                paid,
                changed,
                pooled: paid.is_some(),
            });
        }
        let more = items.len() > 50;
        if more {
            items.pop();
        }
        Ok(Dashboard {
            prices,
            items,
            more,
            paid,
            settings: mood.settings.into_values().collect(),
            purse,
        })
    }

    pub fn history(&self, uuid: &str) -> anyhow::Result<Option<History>> {
        let connection = self.store.connect()?;
        let mut statement = connection.prepare(
            "SELECT i.item_key,i.tier,i.crafted_by,i.owner_id,p.instance_id,
                    h.sequence,h.changed_ms,h.reason,h.character_id,h.username
             FROM item_instances i JOIN item_ownership h ON h.instance_id=i.id
             LEFT JOIN market_pool p ON p.instance_id=i.id
             WHERE i.id=?1 ORDER BY h.sequence",
        )?;
        let mut rows = statement.query([uuid])?;
        let Some(first) = rows.next()? else {
            return Ok(None);
        };
        let key: String = first.get(0)?;
        let tier: i64 = first.get(1)?;
        let maker: String = first.get(2)?;
        let owner: Option<i64> = first.get(3)?;
        let pooled = first.get::<_, Option<String>>(4)?.is_some();
        let mut events = vec![Event {
            sequence: first.get(5)?,
            time: first.get(6)?,
            reason: first.get(7)?,
            character: first.get(8)?,
            username: first.get(9)?,
        }];
        while let Some(row) = rows.next()? {
            events.push(Event {
                sequence: row.get(5)?,
                time: row.get(6)?,
                reason: row.get(7)?,
                character: row.get(8)?,
                username: row.get(9)?,
            });
        }
        Ok(Some(History {
            uuid: uuid.to_string(),
            key,
            tier,
            maker,
            owner,
            pooled,
            events,
        }))
    }

    /// Take one item out of the pool for a chest: a random one of the chest's
    /// tier, or of the closest lower tier in stock. The item belongs to nobody
    /// until a player takes it from the chest.
    pub fn take_for_chest(&self, tier: i64) -> anyhow::Result<Option<Prize>> {
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let prize = transaction
            .query_row(
                "SELECT i.id,i.item_key,i.tier,i.crafted_by
                 FROM market_pool p JOIN item_instances i ON i.id=p.instance_id
                 WHERE p.tier<=?1 AND i.owner_id IS NULL
                 ORDER BY p.tier DESC,random() LIMIT 1",
                [tier],
                |row| {
                    Ok(Prize {
                        uuid: row.get(0)?,
                        key: row.get(1)?,
                        tier: row.get(2)?,
                        maker: row.get(3)?,
                    })
                },
            )
            .optional()?;
        if let Some(prize) = &prize {
            let now = clock::now_ms();
            self.remove(&transaction, prize)?;
            item_history::log(&transaction, &prize.uuid, None, "chest_opened", now)?;
        }
        transaction.commit()?;
        Ok(prize)
    }

    /// A random item from the pool for a quest reward, of a tier from `lowest`
    /// to `highest`. Without any it is one of the closest lower tier. Nothing
    /// is taken yet, see `claim`.
    pub fn choose(
        &self,
        lowest: i64,
        highest: i64,
        suits: impl Fn(&Prize) -> bool,
    ) -> anyhow::Result<Option<Prize>> {
        let connection = self.store.connect()?;
        let mut statement = connection.prepare(
            "SELECT i.id,i.item_key,i.tier,i.crafted_by
             FROM market_pool p JOIN item_instances i ON i.id=p.instance_id
             WHERE p.tier<=?1 AND i.owner_id IS NULL
             ORDER BY min(p.tier,?2) DESC,random()",
        )?;
        let mut rows = statement.query([highest, lowest])?;
        while let Some(row) = rows.next()? {
            let prize = Prize {
                uuid: row.get(0)?,
                key: row.get(1)?,
                tier: row.get(2)?,
                maker: row.get(3)?,
            };
            if suits(&prize) {
                return Ok(Some(prize));
            }
        }
        Ok(None)
    }

    /// Hand an item of the pool to a character.
    pub fn claim(
        &self,
        connection: &Connection,
        prize: &Prize,
        character: i64,
    ) -> anyhow::Result<()> {
        self.remove(connection, prize)?;
        let now = clock::now_ms();
        let owner = Some(character);
        item_history::transfer(connection, &prize.uuid, None, owner, "quest_reward", now)
    }

    /// Take an item out of the pool. With less in stock its price rises faster,
    /// so what it gained so far is written down first.
    fn remove(&self, connection: &Connection, prize: &Prize) -> anyhow::Result<()> {
        let group: Option<String> = connection
            .query_row(
                "SELECT category FROM market_series WHERE item_key=?1 AND tier=?2
                 ORDER BY id DESC LIMIT 1",
                params![prize.key, prize.tier],
                |row| row.get(0),
            )
            .optional()?;
        let settled = match group {
            Some(group) => {
                let market_type = MarketType {
                    key: prize.key.clone(),
                    tier: prize.tier,
                    group,
                };
                let mood = self.mood(connection)?;
                let (price, _) = self.price(connection, &market_type, &mood)?;
                Self::save_price(connection, &market_type, &price)?;
                Some((market_type, mood, price))
            }
            None => None,
        };
        let changed = connection.execute(
            "DELETE FROM market_pool WHERE instance_id=?1",
            [&prize.uuid],
        )?;
        if changed != 1 {
            bail!("Market item already claimed");
        }
        if let Some((market_type, mood, price)) = settled {
            let pricing = mood.pricing(&market_type)?;
            self.record(connection, &market_type, pricing, &price, 0)?;
        }
        Ok(())
    }
}

/// A recorded state of one item.
struct State {
    stock: i64,
    price: Price,
    policy: Policy,
}

impl State {
    fn sample(&self, at: i64, purses: &[Purse], tuning: &Tuning) -> Sample {
        let next = purses.partition_point(|purse| purse.updated <= at);
        let purse = purses[next.saturating_sub(1)];
        let rule = &self.policy.pricing.rule;
        let price = self.price.at(rule, self.stock, at);
        Sample {
            at,
            offer: price.offer(self.policy.cost, rule, &purse, tuning),
            stock: self.stock,
            demand: price.demand() * 100.0,
            purse: purse.gold(tuning),
        }
    }
}

fn push_unique(
    types: &mut Vec<MarketType>,
    seen: &mut HashSet<(String, i64, String)>,
    market_type: MarketType,
) {
    let key = (
        market_type.key.clone(),
        market_type.tier,
        market_type.group.clone(),
    );
    if seen.insert(key) {
        types.push(market_type);
    }
}

const DAY_MS: i64 = 86_400_000;
/// How finely the history of the purse is kept.
const BUCKET_MS: i64 = 300_000;

/// Players see this when somebody else sold first.
pub const OFFER_CHANGED: &str = "The offer changed. Look at the new price.";

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::sync::Arc;

    fn rules_path() -> &'static Path {
        Path::new(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../data/black_market.json"
        ))
    }

    fn fixture() -> (tempfile::TempDir, Arc<Store>, BlackMarket) {
        let directory = tempfile::tempdir().unwrap();
        let store = Arc::new(Store::open(directory.path().join("mmo.sqlite")).unwrap());
        let mut market = BlackMarket::load(store.clone(), rules_path()).unwrap();
        // These tests are about the bookkeeping. The numbers in the file change
        // whenever the economy is balanced.
        market.tuning = Tuning {
            income: 3000.0,
            demand: 1.0,
        };
        for rule in market.rules.values_mut() {
            *rule = Rule {
                start: 1.5,
                lowest: 0.5,
                highest: 6.0,
                daily_sales: 3.0,
                daily_rise: 0.15,
            };
        }
        for tier in 1..=6 {
            let cost = [100.0, 500.0, 2000.0, 9000.0, 40_000.0, 200_000.0][tier as usize - 1];
            for key in ["weapon1", "armor1", "accessory1"] {
                market.costs.insert((key.to_string(), tier), cost);
            }
        }
        (directory, store, market)
    }

    fn resolve(key: &str, tier: i64) -> MarketType {
        let group = if key.starts_with("weapon") {
            "weapon"
        } else if key.starts_with("accessory") {
            "accessory"
        } else {
            "armor"
        };
        MarketType {
            key: key.to_string(),
            tier,
            group: group.to_string(),
        }
    }

    fn account(store: &Store, name: &str) -> i64 {
        let account = store.authenticate(name, "secret", true, false).unwrap();
        assert!(account > 0);
        account
    }

    fn hero(store: &Store, account: i64) -> i64 {
        store.list(account).unwrap()[0].id
    }

    fn item(uuid: &str, maker: &str) -> Value {
        json!({
            "instanceId": uuid,
            "key": "weapon1",
            "tier": 1,
            "count": 1,
            "craftedBy": maker,
        })
    }

    #[test]
    fn offers_match_the_quote_of_each_type() {
        let (_directory, _store, market) = fixture();
        let types: Vec<MarketType> = (1..=3)
            .flat_map(|tier| ["weapon1", "accessory1", "armor1"].map(|key| resolve(key, tier)))
            .collect();
        let offers = market.offers(types.clone()).unwrap();
        assert_eq!(offers.len(), types.len());
        for (gear, offer) in types.into_iter().zip(offers) {
            assert_eq!(offer.market_type, gear);
            let slot = BTreeMap::from([("0".to_string(), gear)]);
            assert_eq!(market.quotes(&slot).unwrap()["0"], offer.price);
            assert_eq!((offer.price > 0, offer.wanted), (true, 1));
        }
    }

    #[test]
    fn every_recipe_has_a_cost_and_a_rule() {
        let (_directory, store, _) = fixture();
        let market = BlackMarket::load(store, rules_path()).unwrap();
        assert_eq!(market.rules.len(), 18);
        assert_eq!(market.costs.len(), 318);
        assert!(market.costs.values().all(|cost| *cost > 0.0));
        // Gear without a recipe counts as an average piece of its tier.
        let found = market.cost(&resolve("weapon_of_old", 1));
        assert!(found > 50.0 && found < 200.0, "{found}");
    }

    /// Sell one more of these and return what it brought.
    fn sell(store: &Store, market: &BlackMarket, gear: &MarketType, uuid: &str) -> i64 {
        let price = market.offers(vec![gear.clone()]).unwrap()[0].price;
        let sale = Sale {
            market_type: gear.clone(),
            uuid: uuid.to_string(),
            price,
            unrecorded: true,
        };
        let connection = store.connect().unwrap();
        market.accept(&connection, &sale, 1).unwrap();
        price
    }

    #[test]
    fn a_sale_lowers_its_own_price_and_empties_the_purse() {
        let (_directory, store, market) = fixture();
        let account = account(&store, "Seller");
        assert_eq!(hero(&store, account), 1);
        let (sword, helmet) = (resolve("weapon1", 3), resolve("armor1", 3));
        let purse = || BlackMarket::purse(&store.connect().unwrap(), clock::now_ms()).unwrap();
        let offer = |gear: &MarketType| market.offers(vec![gear.clone()]).unwrap()[0].price;
        assert_eq!((offer(&sword), offer(&helmet)), (3000, 3000));
        let first = sell(&store, &market, &sword, "one");
        let second = sell(&store, &market, &sword, "two");
        assert_eq!(first, 3000);
        assert!((2000..2500).contains(&second), "{second}");
        assert!(offer(&sword) < second);
        // Something else still brings nearly as much.
        assert!((2950..3000).contains(&offer(&helmet)), "{}", offer(&helmet));
        let spent = (first + second) as f64;
        let full = purse().full(&market.tuning);
        assert!((full - purse().gold(&market.tuning) - spent).abs() < 1.0);
        // Work fills it again.
        market.earn(1200).unwrap();
        assert!(purse().fill > 1.0);
        assert!(purse().players > 1.0);

        // An old, higher price is not paid. A lower one is.
        let connection = store.connect().unwrap();
        let mut late = Sale {
            market_type: sword.clone(),
            uuid: "three".to_string(),
            price: first,
            unrecorded: true,
        };
        let error = market.accept(&connection, &late, 1).unwrap_err();
        assert_eq!(error.to_string(), OFFER_CHANGED);
        late.price = 100;
        market.accept(&connection, &late, 1).unwrap();
    }

    #[test]
    fn the_dashboard_can_tune_the_purse() {
        let (_directory, store, market) = fixture();
        let view = || {
            let types = [resolve("weapon1", 3)];
            market.dashboard(&types, resolve, false, "", 0).unwrap()
        };
        let before = view();
        assert_eq!(before.purse.revision, 0);
        assert_eq!(before.purse.gold, 3000.0 * 24.0 * 15.0);
        let mut change = TuningChange {
            tuning: Tuning {
                income: 6000.0,
                demand: 2.0,
            },
            gold: None,
            endless: false,
            revision: 0,
        };
        market.tune(&change).unwrap();
        let richer = view();
        assert_eq!(richer.purse.revision, 1);
        assert_eq!(richer.purse.gold, before.purse.gold * 2.0);
        assert_eq!(richer.prices[0].offer, before.prices[0].offer);
        assert_eq!(
            richer.prices[0].daily_sales,
            before.prices[0].daily_sales * 2.0
        );
        // Half the gold is half the price, for everything at once.
        assert!(
            market
                .tune(&change)
                .unwrap_err()
                .to_string()
                .contains("Reload")
        );
        change.revision = 1;
        change.gold = Some(richer.purse.full / 2.0);
        market.tune(&change).unwrap();
        assert_eq!(view().prices[0].offer, before.prices[0].offer / 2);
        // An endless purse pays the full price again and does not run out.
        change.revision = 2;
        change.gold = None;
        change.endless = true;
        market.tune(&change).unwrap();
        assert!(view().purse.endless);
        assert_eq!(view().prices[0].offer, before.prices[0].offer);
        let account = account(&store, "Seller");
        assert_eq!(hero(&store, account), 1);
        sell(&store, &market, &resolve("weapon1", 6), "one");
        assert_eq!(view().purse.fill, 0.5);
        assert!(view().purse.paid_day > 0);
        change.revision = 3;
        change.gold = Some(richer.purse.full * 2.0);
        assert!(market.tune(&change).is_err());
        change.gold = None;
        change.tuning.income = 0.0;
        assert!(market.tune(&change).is_err());
        change.tuning.income = f64::NAN;
        assert!(market.tune(&change).is_err());
        drop(store);
    }

    #[test]
    fn history_from_before_the_elastic_prices_is_skipped() {
        let (_directory, store, market) = fixture();
        let sword = resolve("weapon1", 1);
        store
            .connect()
            .unwrap()
            .execute(
                "INSERT INTO market_series(item_key,tier,category,at_ms,stock,unmet,multiplier,updated_ms,policy,paid)
                 VALUES('weapon1',1,'weapon',?1,0,40,1,?1,'{\"pricing\":{\"group\":\"weapon\",\"tier\":1,\"base\":50},\"rule\":{}}',70)",
                [clock::now_ms() - 1_800_000],
            )
            .unwrap();
        market
            .start_tracking(std::slice::from_ref(&sword), resolve)
            .unwrap();
        let trends = market.trends("weapon1", 1, 1).unwrap();
        assert!(trends.samples.iter().all(|sample| sample.offer == 150));
        assert_eq!(trends.payments[0].gold, 70);
    }

    #[test]
    fn unrecorded_gear_joins_the_pool_when_sold() {
        let (_directory, store, market) = fixture();
        let weapon = resolve("weapon1", 6);
        let seller_account = account(&store, "Finder");
        let seller = hero(&store, seller_account);
        store.inventory(seller, r#"{"gold":0}"#).unwrap();
        let sale = Sale {
            market_type: weapon,
            uuid: "found-1".to_string(),
            price: 50_000, // Less than the offer is fine.
            unrecorded: true,
        };
        let sold = json!({"gold": 50_000}).to_string();
        assert!(
            store
                .save_inventory(&market, seller, 0, &sold, "black_market_sale", Some(&sale))
                .unwrap()
        );
        let prize = market.take_for_chest(6).unwrap().unwrap();
        assert_eq!((prize.uuid.as_str(), prize.tier), ("found-1", 6));
    }

    #[test]
    fn start_tracking_records_one_series_row_per_type() {
        let (_directory, store, market) = fixture();
        let weapon = resolve("weapon1", 1);
        market
            .start_tracking(std::slice::from_ref(&weapon), resolve)
            .unwrap();
        let count = || -> i64 {
            store
                .connect()
                .unwrap()
                .query_row(
                    "SELECT count(*) FROM market_series WHERE item_key='weapon1' AND tier=1",
                    [],
                    |row| row.get(0),
                )
                .unwrap()
        };
        assert_eq!(count(), 1);
        market.start_tracking(&[weapon], resolve).unwrap();
        assert_eq!(count(), 1);

        let connection = store.connect().unwrap();
        let (stock, glut, level, paid): (i64, f64, f64, i64) = connection
            .query_row(
                "SELECT stock,unmet,multiplier,paid FROM market_series
                 WHERE item_key='weapon1' AND tier=1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
            )
            .unwrap();
        assert_eq!((stock, glut, level, paid), (0, 0.0, 1.0, 0));
    }

    #[test]
    fn market_sale_claim_history_and_trends() {
        let (_directory, store, market) = fixture();
        let weapon = resolve("weapon1", 1);
        market
            .start_tracking(std::slice::from_ref(&weapon), resolve)
            .unwrap();

        let seller_account = account(&store, "Seller");
        let seller = hero(&store, seller_account);
        store.inventory(seller, r#"{"gold":0}"#).unwrap();
        let sold_item = item("sold-1", "Seller");
        let crafted = json!({"gold":0,"slots":{"0":sold_item.clone()}}).to_string();
        assert!(
            store
                .save_inventory(&market, seller, 0, &crafted, "craft", None)
                .unwrap()
        );

        let slots = BTreeMap::from([("slots.0".to_string(), weapon.clone())]);
        let price = market.quotes(&slots).unwrap()["slots.0"];
        assert_eq!(price, 150);

        let sold = json!({"gold": price}).to_string();
        let sale = Sale {
            market_type: weapon.clone(),
            uuid: "sold-1".to_string(),
            price,
            unrecorded: false,
        };
        assert!(
            store
                .save_inventory(&market, seller, 1, &sold, "black_market_sale", Some(&sale))
                .unwrap()
        );

        {
            let connection = store.connect().unwrap();
            let (owner, paid, _sold_ms): (Option<i64>, i64, i64) = connection
                .query_row(
                    "SELECT i.owner_id,p.paid,p.sold_ms FROM item_instances i
                     JOIN market_pool p ON p.instance_id=i.id WHERE i.id='sold-1'",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            assert_eq!(owner, None);
            assert_eq!(paid, price);

            let (stock, paid): (i64, i64) = connection
                .query_row(
                    "SELECT stock,paid FROM market_series
                     WHERE item_key='weapon1' AND tier=1 ORDER BY id DESC LIMIT 1",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?)),
                )
                .unwrap();
            assert_eq!((stock, paid), (1, price));
        }

        let history = market.history("sold-1").unwrap().unwrap();
        assert_eq!(history.owner, None);
        assert!(history.pooled);
        assert_eq!(history.events.len(), 2);
        assert_eq!(history.events[0].reason, "craft");
        assert_eq!(history.events[0].username.as_deref(), Some("Seller"));
        assert_eq!(history.events[1].reason, "black_market_sale");
        assert_eq!(history.events[1].character, None);

        let dashboard = market
            .dashboard(std::slice::from_ref(&weapon), resolve, false, "", 0)
            .unwrap();
        assert_eq!(dashboard.prices.len(), 1);
        assert!(dashboard.prices[0].offer < price);
        assert_eq!(dashboard.prices[0].stock, 1);
        assert_eq!(dashboard.prices[0].cost, 100.0);
        assert_eq!(dashboard.prices[0].wanted, 0);
        assert_eq!(dashboard.purse.paid_day, price);
        assert_eq!(dashboard.paid, price);
        assert_eq!(dashboard.items.len(), 1);
        assert_eq!(dashboard.items[0].uuid, "sold-1");
        assert_eq!(dashboard.items[0].paid, Some(price));
        assert!(dashboard.items[0].pooled);
        assert!(!dashboard.more);
        assert!(
            dashboard
                .settings
                .iter()
                .any(|setting| setting.key() == "weapon1" && setting.revision == 0)
        );

        let buyer_account = account(&store, "Buyer");
        let buyer = hero(&store, buyer_account);
        store.inventory(buyer, r#"{"gold":0}"#).unwrap();
        assert!(market.take_for_chest(0).unwrap().is_none());
        let prize = market.take_for_chest(6).unwrap().unwrap();
        assert_eq!(prize.uuid, "sold-1");
        assert_eq!(prize.maker, "Seller");
        assert!(market.take_for_chest(6).unwrap().is_none());
        let taken = json!({"gold":0,"slots":{"0":sold_item}}).to_string();
        assert!(
            store
                .save_inventory(&market, buyer, 0, &taken, "chest_loot", None)
                .unwrap()
        );
        let connection = store.connect().unwrap();
        let owner: Option<i64> = connection
            .query_row(
                "SELECT owner_id FROM item_instances WHERE id='sold-1'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(owner, Some(buyer));
        let pooled: i64 = connection
            .query_row("SELECT count(*) FROM market_pool", [], |row| row.get(0))
            .unwrap();
        assert_eq!(pooled, 0);
        let (stock, paid): (i64, i64) = connection
            .query_row(
                "SELECT stock,paid FROM market_series
                 WHERE item_key='weapon1' AND tier=1 ORDER BY id DESC LIMIT 1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!((stock, paid), (0, 0));

        let history = market.history("sold-1").unwrap().unwrap();
        assert_eq!(history.owner, Some(buyer));
        assert!(!history.pooled);
        assert_eq!(history.events.len(), 4);
        assert_eq!(history.events[2].reason, "chest_opened");
        assert_eq!(history.events[2].character, None);
        assert_eq!(history.events[3].reason, "chest_loot");
        assert_eq!(history.events[3].character, Some(buyer));
        assert_eq!(history.events[3].username.as_deref(), Some("Buyer"));

        let all = market
            .dashboard(std::slice::from_ref(&weapon), resolve, true, "weapon", 0)
            .unwrap();
        assert_eq!(all.items.len(), 1);
        assert_eq!(all.items[0].uuid, "sold-1");
        assert_eq!(all.items[0].paid, None);
        assert!(!all.items[0].pooled);
        assert_eq!(all.paid, 0);
        let pooled = market
            .dashboard(std::slice::from_ref(&weapon), resolve, false, "", 0)
            .unwrap();
        assert!(pooled.items.is_empty());

        let trends = market.trends("weapon1", 1, 1).unwrap();
        assert!(!trends.samples.is_empty());
        assert_eq!(trends.samples.last().unwrap().at, trends.end);
        assert_eq!(trends.payments.len(), 1);
        assert_eq!(trends.payments[0].gold, price);
        assert_eq!(trends.payments[0].market_gold, price);
        assert_eq!(trends.payments[0].sales, 1);
        assert!(market.trends("weapon1", 1, 2).is_err());
    }

    #[test]
    fn market_configure_updates_settings_and_records_series() {
        let (_directory, store, market) = fixture();
        market
            .start_tracking(&[resolve("weapon1", 1)], resolve)
            .unwrap();
        let base = {
            let connection = store.connect().unwrap();
            market.settings(&connection).unwrap()["weapon1"].clone()
        };
        assert_eq!(base.revision, 0);

        let offer = || market.offers(vec![resolve("weapon1", 1)]).unwrap()[0].price;
        assert_eq!(offer(), 150);
        let mut changed = base.clone();
        changed.rule.start = 3.0;
        changed.rule.daily_sales = 8.0;
        market.configure(&changed, resolve).unwrap();
        assert_eq!(offer(), 300);
        let updated = {
            let connection = store.connect().unwrap();
            market.settings(&connection).unwrap()["weapon1"].clone()
        };
        assert_eq!(updated.revision, 1);
        assert_eq!(updated.rule, changed.rule);

        let refused = |pricing: &Pricing| {
            let error = market.configure(pricing, resolve).unwrap_err();
            error.to_string()
        };
        assert!(refused(&base).contains("This rule changed. Reload the rule before saving."));
        let mut invalid = updated.clone();
        invalid.rule.lowest = 4.0;
        assert!(refused(&invalid).contains("lowest ≤ start ≤ highest"));
        let mut invalid = updated.clone();
        invalid.rule.daily_rise = f64::NAN;
        assert!(refused(&invalid).contains("ordinary numbers"));
        let mut invalid = updated.clone();
        invalid.tier = 7;
        assert!(refused(&invalid).contains("Unknown equipment group or tier."));

        let rows: i64 = store
            .connect()
            .unwrap()
            .query_row(
                "SELECT count(*) FROM market_series WHERE item_key='weapon1' AND tier=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(rows, 2);
    }

    #[test]
    fn exchange_checks_revisions_and_swaps_instances() {
        let (_directory, store, market) = fixture();
        let alice_account = account(&store, "Alice");
        let bob_account = account(&store, "Bob");
        let alice = hero(&store, alice_account);
        let bob = hero(&store, bob_account);
        store.inventory(alice, r#"{"gold":0}"#).unwrap();
        store.inventory(bob, r#"{"gold":0}"#).unwrap();
        let alice_item = item("alice-1", "Alice");
        let bob_item = item("bob-1", "Bob");
        let alice_snapshot = json!({"gold":0,"slots":{"0":alice_item}}).to_string();
        let bob_snapshot = json!({"gold":0,"slots":{"0":bob_item}}).to_string();
        assert!(
            store
                .save_inventory(&market, alice, 0, &alice_snapshot, "craft", None)
                .unwrap()
        );
        assert!(
            store
                .save_inventory(&market, bob, 0, &bob_snapshot, "craft", None)
                .unwrap()
        );
        let alice_trade = json!({"gold":0,"slots":{"0":bob_item}}).to_string();
        let bob_trade = json!({"gold":0,"slots":{"0":alice_item}}).to_string();
        let a = TradeSide {
            id: alice,
            revision: 1,
            snapshot: alice_trade,
            instances: vec!["alice-1".to_string()],
        };
        let b = TradeSide {
            id: bob,
            revision: 1,
            snapshot: bob_trade,
            instances: vec!["bob-1".to_string()],
        };
        store.exchange(&a, &b).unwrap();
        {
            let connection = store.connect().unwrap();
            let owner = |uuid: &str| -> Option<i64> {
                connection
                    .query_row(
                        "SELECT owner_id FROM item_instances WHERE id=?1",
                        [uuid],
                        |row| row.get(0),
                    )
                    .unwrap()
            };
            assert_eq!(owner("alice-1"), Some(bob));
            assert_eq!(owner("bob-1"), Some(alice));
            for character in [alice, bob] {
                let (revision, actions): (i64, i64) = connection
                    .query_row(
                        "SELECT revision,(SELECT count(*) FROM character_action_log
                         WHERE character_id=?1 AND action='direct_trade') FROM character_inventory
                         WHERE character_id=?1",
                        [character],
                        |row| Ok((row.get(0)?, row.get(1)?)),
                    )
                    .unwrap();
                assert_eq!(revision, 2);
                assert_eq!(actions, 1);
            }
        }

        let failed_a = TradeSide {
            id: alice,
            revision: 99,
            snapshot: json!({"gold":0}).to_string(),
            instances: vec![],
        };
        let failed_b = TradeSide {
            id: bob,
            revision: 2,
            snapshot: json!({"gold":0}).to_string(),
            instances: vec![],
        };
        let error = store
            .exchange(&failed_a, &failed_b)
            .unwrap_err()
            .to_string();
        assert_eq!(error, "Inventory changed. Trade cancelled.");
        let connection = store.connect().unwrap();
        let revision: i64 = connection
            .query_row(
                "SELECT revision FROM character_inventory WHERE character_id=?1",
                [alice],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(revision, 2);
    }

    #[test]
    fn complete_quest_writes_inventory_and_state_atomically() {
        let (_directory, store, _market) = fixture();
        let quester_account = account(&store, "Quester");
        let quester = hero(&store, quester_account);
        store.inventory(quester, r#"{"gold":0}"#).unwrap();
        assert!(store.accept_quest(quester, "intro", "{}", 1, 100).unwrap());
        let snapshot = r#"{"gold":5}"#;
        assert!(
            store
                .complete_quest(
                    quester,
                    0,
                    snapshot,
                    "intro",
                    r#"{"kills":1}"#,
                    2,
                    500,
                    |_| Ok(())
                )
                .unwrap()
        );
        {
            let connection = store.connect().unwrap();
            let row = store.quests(quester).unwrap().remove(0);
            assert_eq!(row.state, "completed");
            assert_eq!(row.progress, r#"{"kills":1}"#);
            assert_eq!(row.definition_version, 2);
            assert_eq!(row.completed_at, Some(500));
            assert_eq!(row.updated_at, 500);
            let revision: i64 = connection
                .query_row(
                    "SELECT revision FROM character_inventory WHERE character_id=?1",
                    [quester],
                    |row| row.get(0),
                )
                .unwrap();
            assert_eq!(revision, 1);
            let ledger: (i64, i64, String) = connection
                .query_row(
                    "SELECT delta,balance_after,reason FROM gold_ledger
                     WHERE character_id=?1 ORDER BY id DESC LIMIT 1",
                    [quester],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            assert_eq!(ledger, (5, 5, "quest_complete".to_string()));
        }
        assert!(store.accept_quest(quester, "cave", "{}", 1, 600).unwrap());
        assert!(
            !store
                .complete_quest(
                    quester,
                    0,
                    r#"{"gold":9}"#,
                    "cave",
                    "{}",
                    1,
                    700,
                    |_| Ok(())
                )
                .unwrap()
        );
        assert!(
            !store
                .complete_quest(
                    quester,
                    1,
                    r#"{"gold":9}"#,
                    "missing",
                    "{}",
                    1,
                    700,
                    |_| Ok(())
                )
                .unwrap()
        );
        let connection = store.connect().unwrap();
        let snapshot: String = connection
            .query_row(
                "SELECT snapshot FROM character_inventory WHERE character_id=?1",
                [quester],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(snapshot, r#"{"gold":5}"#);
        let revision: i64 = connection
            .query_row(
                "SELECT revision FROM character_inventory WHERE character_id=?1",
                [quester],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(revision, 1);
        let row = store
            .quests(quester)
            .unwrap()
            .into_iter()
            .find(|row| row.quest_id == "cave")
            .unwrap();
        assert_eq!(row.state, "active");
    }

    use crate::storage::store::TradeSide;
    use serde_json::Value;
}
