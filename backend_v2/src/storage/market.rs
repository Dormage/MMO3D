//! The Black Market buys any amount of every piece of gear. Each item has a
//! daily demand it pays the going price for. Every further one pays a little
//! less, down to a floor. At midnight UTC the demand starts anew: the price
//! then rises when too little was brought, and falls back towards the standard
//! price when the demand was met. All of that follows from the last recorded
//! state, so no polling task or periodic writes are needed.

use std::collections::{BTreeMap, HashSet};
use std::path::Path;
use std::sync::Arc;

use anyhow::{Context, bail};
use rusqlite::{Connection, OptionalExtension, params};
use serde::{Deserialize, Serialize};

use crate::clock;
use crate::storage::item_history;
use crate::storage::store::Store;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct Rule {
    base_price: i64,
    min_price: i64,
    max_price: i64,
    daily_target_quantity: i64,
    /// How much the price rises per hour, as a share of the base price, while
    /// nobody sells the item.
    hourly_growth_rate: f64,
    /// What each item beyond the daily demand leaves of the price.
    oversupply_decay: f64,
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
    pub wanted: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Prize {
    pub uuid: String,
    pub key: String,
    pub tier: i64,
    pub maker: String,
}

#[derive(Debug, Clone, Copy, PartialEq)]
struct Demand {
    /// What is left of today's demand. Below zero once more was sold.
    unmet: f64,
    /// Today's price as a share of the base price.
    multiplier: f64,
    stock: i64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct Policy {
    pricing: Pricing,
    rule: Rule,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct State {
    stock: i64,
    unmet: f64,
    multiplier: f64,
    updated: Option<i64>,
    policy: Policy,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Sample {
    pub at: i64,
    pub offer: i64,
    pub stock: i64,
    pub demand: f64,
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

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Pricing {
    pub group: String,
    pub tier: i64,
    pub base: i64,
    pub min: i64,
    pub max: i64,
    pub daily_target: i64,
    pub growth: f64,
    pub revision: i64,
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
    pub demand: f64,
    pub cap: i64,
    pub daily_target: i64,
    #[serde(rename = "floor")]
    pub floor: i64,
    pub ceiling: i64,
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
    store: Arc<Store>,
}

impl BlackMarket {
    pub fn load(store: Arc<Store>, rules_path: &Path) -> anyhow::Result<Self> {
        let text = std::fs::read_to_string(rules_path)
            .with_context(|| format!("reading {}", rules_path.display()))?;
        let rules: BTreeMap<String, Rule> = serde_json::from_str(&text)
            .with_context(|| format!("parsing {}", rules_path.display()))?;
        Ok(Self { rules, store })
    }

    fn rule(&self, market_type: &MarketType) -> anyhow::Result<&Rule> {
        let key = format!("{}{}", market_type.group, market_type.tier);
        self.rules
            .get(&key)
            .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))
    }

    fn settings(&self, connection: &Connection) -> anyhow::Result<BTreeMap<String, Pricing>> {
        let mut result = BTreeMap::new();
        for (key, rule) in &self.rules {
            let Some((index, tier_char)) = key.char_indices().last() else {
                continue;
            };
            let group = key[..index].to_string();
            let tier = tier_char.to_digit(10).map(i64::from).unwrap_or(-1);
            let pricing = Pricing {
                group,
                tier,
                base: rule.base_price,
                min: rule.min_price,
                max: rule.max_price,
                daily_target: rule.daily_target_quantity,
                growth: rule.hourly_growth_rate,
                revision: 0,
            };
            result.insert(pricing.key(), pricing);
        }
        let mut statement = connection.prepare(
            "SELECT category,tier,base,minimum,maximum,daily_target,growth,revision FROM market_pricing",
        )?;
        let rows = statement.query_map([], |row| {
            Ok(Pricing {
                group: row.get(0)?,
                tier: row.get(1)?,
                base: row.get(2)?,
                min: row.get(3)?,
                max: row.get(4)?,
                daily_target: row.get(5)?,
                growth: row.get(6)?,
                revision: row.get(7)?,
            })
        })?;
        for row in rows {
            let pricing = row?;
            result.insert(pricing.key(), pricing);
        }
        Ok(result)
    }

    fn record(
        &self,
        connection: &Connection,
        market_type: &MarketType,
        pricing: &Pricing,
        now: i64,
        paid: i64,
    ) -> anyhow::Result<()> {
        let policy = Policy {
            pricing: pricing.clone(),
            rule: self.rule(market_type)?.clone(),
        };
        let policy = serde_json::to_string(&policy)?;
        connection.execute(
            "INSERT INTO market_series(item_key,tier,category,at_ms,stock,unmet,multiplier,updated_ms,policy,paid)
             SELECT ?1,?2,?3,?4,(SELECT count(*) FROM market_pool WHERE item_key=?1 AND tier=?2),
                    coalesce(unmet,0),coalesce(multiplier,1),updated_ms,?5,?6
             FROM (SELECT 1) LEFT JOIN market_demand ON item_key=?1 AND tier=?2",
            params![
                market_type.key,
                market_type.tier,
                market_type.group,
                now,
                policy,
                paid
            ],
        )?;
        Ok(())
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
        let mut statement = connection.prepare("SELECT item_key,tier FROM market_demand")?;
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
        let prices = self.settings(&transaction)?;
        let now = clock::now_ms();
        let mut latest = transaction.prepare(
            "SELECT policy FROM market_series WHERE item_key=?1 AND tier=?2
             ORDER BY at_ms DESC,id DESC LIMIT 1",
        )?;
        for market_type in &types {
            let key = format!("{}{}", market_type.group, market_type.tier);
            let pricing = prices
                .get(&key)
                .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
            // Without this row an item nobody ever sold could not get dearer.
            transaction.execute(
                "INSERT OR IGNORE INTO market_demand VALUES(?1,?2,?3,1,0,?4)",
                params![market_type.key, market_type.tier, pricing.daily_target, now],
            )?;
            let policy = serde_json::to_string(&Policy {
                pricing: pricing.clone(),
                rule: self.rule(market_type)?.clone(),
            })?;
            let previous: Option<String> = latest
                .query_row(params![market_type.key, market_type.tier], |row| row.get(0))
                .optional()?;
            if previous.as_deref() == Some(policy.as_str()) {
                continue;
            }
            self.record(&transaction, market_type, pricing, now, 0)?;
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
        let end = clock::now_ms();
        let start = end - hours * 3_600_000;
        let interval = hours * 3_600_000 / 60;
        let mut samples = Vec::new();
        let mut payments = Vec::new();

        let rows = {
            let mut statement = transaction.prepare(
                "SELECT at_ms,stock,unmet,multiplier,updated_ms,policy FROM market_series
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
                    row.get::<_, Option<i64>>(4)?,
                    row.get::<_, String>(5)?,
                ))
            })?;
            rows.collect::<Result<Vec<_>, _>>()?
        };

        let mut state: Option<State> = None;
        let mut next = start;
        let mut step = interval;
        let mut previous: Option<String> = None;
        let mut policy: Option<Policy> = None;
        for (at, stock, unmet, multiplier, updated, json) in rows {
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
            if previous.as_deref() != Some(json.as_str()) {
                policy =
                    Some(serde_json::from_str(&json).context("reading market history policy")?);
            }
            previous = Some(json);
            let clock = updated;
            let current = State {
                stock,
                unmet,
                multiplier,
                updated: clock,
                policy: policy
                    .clone()
                    .ok_or_else(|| anyhow::anyhow!("Missing market history policy"))?,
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

    pub fn configure<F>(&self, pricing: &Pricing, resolve: F) -> anyhow::Result<()>
    where
        F: Fn(&str, i64) -> MarketType,
    {
        if !(1..=6).contains(&pricing.tier) || !self.rules.contains_key(&pricing.key()) {
            bail!("Unknown equipment group or tier.");
        }
        if pricing.min < 1 || pricing.min > pricing.base || pricing.base > pricing.max {
            bail!("Prices must be positive with minimum ≤ base ≤ maximum.");
        }
        if pricing.daily_target < 0
            || !pricing.growth.is_finite()
            || pricing.growth < 0.0
            || pricing.growth > 1_000_000.0
        {
            bail!("Use a nonnegative daily target and a growth rate from 0 to 1000000.");
        }
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        transaction.execute(
            "UPDATE market_pricing SET revision=revision WHERE category=?1 AND tier=?2",
            params![pricing.group, pricing.tier],
        )?;
        let settings = self.settings(&transaction)?;
        let old = settings
            .get(&pricing.key())
            .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
        if pricing.revision != old.revision {
            bail!("This rule changed. Reload the rule before saving.");
        }
        if pricing.daily_target != old.daily_target || pricing.growth != old.growth {
            let now = clock::now_ms();
            let types = {
                let mut statement =
                    transaction.prepare("SELECT item_key FROM market_demand WHERE tier=?1")?;
                let rows = statement.query_map([pricing.tier], |row| row.get::<_, String>(0))?;
                let keys = rows.collect::<Result<Vec<_>, _>>()?;
                keys.into_iter()
                    .map(|key| resolve(&key, pricing.tier))
                    .filter(|market_type| market_type.group == pricing.group)
                    .collect::<Vec<_>>()
            };
            let mut update = transaction.prepare(
                "UPDATE market_demand SET unmet=?1,multiplier=?2,updated_ms=?3
                 WHERE item_key=?4 AND tier=?5",
            )?;
            for market_type in &types {
                let demand = self.demand(&transaction, market_type, now, old)?;
                update.execute(params![
                    demand.unmet + (pricing.daily_target - old.daily_target) as f64,
                    demand.multiplier,
                    now,
                    market_type.key,
                    market_type.tier
                ])?;
            }
        }
        transaction.execute(
            "INSERT OR REPLACE INTO market_pricing
             (category,tier,base,minimum,maximum,daily_target,growth,revision) VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",
            params![
                pricing.group,
                pricing.tier,
                pricing.base,
                pricing.min,
                pricing.max,
                pricing.daily_target,
                pricing.growth,
                pricing.revision + 1
            ],
        )?;
        let changed = clock::now_ms();
        let keys = {
            let mut statement = transaction.prepare(
                "SELECT DISTINCT item_key FROM market_series WHERE category=?1 AND tier=?2",
            )?;
            let rows = statement.query_map(params![pricing.group, pricing.tier], |row| {
                row.get::<_, String>(0)
            })?;
            rows.collect::<Result<Vec<_>, _>>()?
        };
        let current = self
            .settings(&transaction)?
            .get(&pricing.key())
            .cloned()
            .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
        for key in keys {
            let market_type = MarketType {
                key,
                tier: pricing.tier,
                group: pricing.group.clone(),
            };
            self.record(&transaction, &market_type, &current, changed, 0)?;
        }
        transaction.commit()?;
        Ok(())
    }

    fn demand(
        &self,
        connection: &Connection,
        market_type: &MarketType,
        now: i64,
        pricing: &Pricing,
    ) -> anyhow::Result<Demand> {
        let row: Option<(f64, f64, i64, i64)> = connection
            .prepare_cached(
                "SELECT unmet,multiplier,updated_ms,
                        (SELECT count(*) FROM market_pool WHERE item_key=?1 AND tier=?2)
                 FROM market_demand WHERE item_key=?1 AND tier=?2",
            )?
            .query_row(params![market_type.key, market_type.tier], |row| {
                Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?))
            })
            .optional()?;
        let (unmet, multiplier, updated, stock) =
            row.unwrap_or((pricing.daily_target as f64, 1.0, now, 0));
        Ok(evolve(unmet, multiplier, stock, updated, now, pricing))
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
    /// takes today before the price drops.
    pub fn offers(&self, types: Vec<MarketType>) -> anyhow::Result<Vec<Offer>> {
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let now = clock::now_ms();
        let settings = self.settings(&transaction)?;
        types
            .into_iter()
            .map(|market_type| {
                let key = format!("{}{}", market_type.group, market_type.tier);
                let pricing = settings
                    .get(&key)
                    .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
                let demand = self.demand(&transaction, &market_type, now, pricing)?;
                Ok(Offer {
                    price: price(self.rule(&market_type)?, &demand, pricing),
                    wanted: demand.unmet.max(0.0).floor() as i32,
                    market_type,
                })
            })
            .collect()
    }

    pub fn accept(&self, connection: &Connection, sale: &Sale, seller: i64) -> anyhow::Result<()> {
        let now = clock::now_ms();
        let market_type = &sale.market_type;
        let rule = self.rule(market_type)?;
        let settings = self.settings(connection)?;
        let key = format!("{}{}", market_type.group, market_type.tier);
        let pricing = settings
            .get(&key)
            .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
        let demand = self.demand(connection, market_type, now, pricing)?;
        if price(rule, &demand, pricing) != sale.price {
            bail!("Offer changed. Review the new price.");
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
        connection.execute(
            "INSERT OR REPLACE INTO market_demand VALUES(?1,?2,?3,?4,?5,?6)",
            params![
                market_type.key,
                market_type.tier,
                demand.unmet - 1.0,
                demand.multiplier,
                0.0,
                now
            ],
        )?;
        self.record(connection, market_type, pricing, now, sale.price)?;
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
        let now = clock::now_ms();
        let types = Self::collect_types(&transaction, recipes, &resolve)?;
        let settings = self.settings(&transaction)?;
        let mut prices = Vec::new();
        for market_type in &types {
            let key = format!("{}{}", market_type.group, market_type.tier);
            let pricing = settings
                .get(&key)
                .ok_or_else(|| anyhow::anyhow!("Unknown equipment group or tier."))?;
            let demand = self.demand(&transaction, market_type, now, pricing)?;
            let rule = self.rule(market_type)?;
            prices.push(Quote {
                market_type: market_type.clone(),
                offer: price(rule, &demand, pricing),
                stock: demand.stock,
                demand: demand.unmet.max(0.0),
                cap: pricing.daily_target,
                daily_target: pricing.daily_target,
                floor: pricing.min,
                ceiling: pricing.max,
            });
        }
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
            settings: settings.into_values().collect(),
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
            Self::remove(&transaction, &prize.uuid, now)?;
            item_history::log(&transaction, &prize.uuid, None, "chest_opened", now)?;
        }
        transaction.commit()?;
        Ok(prize)
    }

    /// Take an instance out of the pool and record the smaller stock.
    fn remove(connection: &Connection, uuid: &str, now: i64) -> anyhow::Result<()> {
        connection.execute(
            "INSERT INTO market_series(item_key,tier,category,at_ms,stock,unmet,multiplier,updated_ms,policy,paid)
             SELECT s.item_key,s.tier,s.category,?1,s.stock-1,s.unmet,s.multiplier,s.updated_ms,s.policy,0
             FROM market_pool p JOIN market_series s ON p.item_key=s.item_key AND p.tier=s.tier
             WHERE p.instance_id=?2 ORDER BY s.at_ms DESC,s.id DESC LIMIT 1",
            params![now, uuid],
        )?;
        let changed = connection.execute("DELETE FROM market_pool WHERE instance_id=?1", [uuid])?;
        if changed != 1 {
            bail!("Market item already claimed");
        }
        Ok(())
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

fn evolve(
    unmet: f64,
    multiplier: f64,
    stock: i64,
    updated: i64,
    now: i64,
    pricing: &Pricing,
) -> Demand {
    let target = pricing.daily_target as f64;
    let ceiling = pricing.max as f64 / pricing.base as f64;
    let mut demand = Demand {
        unmet: unmet.min(target),
        multiplier,
        stock,
    };
    // Nothing moves any more once an item was at its limit for a while.
    let days = (now.div_euclid(DAY_MS) - updated.div_euclid(DAY_MS)).clamp(0, 1000);
    for _ in 0..days {
        let missing = if target > 0.0 {
            (demand.unmet / target).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let kept = (demand.multiplier - 1.0) * (0.5 + 0.5 * missing);
        demand.multiplier = (1.0 + kept + 24.0 * pricing.growth * missing).min(ceiling);
        demand.unmet = target;
    }
    demand
}

fn price(rule: &Rule, demand: &Demand, pricing: &Pricing) -> i64 {
    let beyond = (1.0 - demand.unmet).max(0.0);
    let offer = pricing.base as f64 * demand.multiplier * rule.oversupply_decay.powf(beyond);
    (offer.round() as i64).clamp(pricing.min, pricing.max)
}

fn sample(state: &State, at: i64) -> Sample {
    let demand = evolve(
        state.unmet,
        state.multiplier,
        state.stock,
        state.updated.unwrap_or(at),
        at,
        &state.policy.pricing,
    );
    Sample {
        at,
        offer: price(&state.policy.rule, &demand, &state.policy.pricing),
        stock: state.stock,
        demand: demand.unmet.max(0.0),
    }
}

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
        // These tests are about the rules. The prices in the file change
        // whenever the economy is balanced.
        for (key, base, min, max) in [
            ("weapon1", 50, 10, 150),
            ("weapon3", 800, 150, 2500),
            ("weapon6", 50_000, 5000, 100_000),
        ] {
            let rule = market.rules.get_mut(key).unwrap();
            (rule.base_price, rule.min_price, rule.max_price) = (base, min, max);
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
            assert!(offer.price > 0 && offer.wanted > 0);
        }
    }

    /// The four promises of the Black Market, one item at a time.
    #[test]
    fn prices_follow_supply_and_the_daily_demand() {
        let (_directory, store, market) = fixture();
        let rule = &market.rules["weapon3"];
        let pricing = market.settings(&store.connect().unwrap()).unwrap()["weapon3"].clone();
        let noon = 100 * DAY_MS + DAY_MS / 2;
        let next_day = noon + DAY_MS;
        let quote = |d: &Demand| price(rule, d, &pricing);
        let start = evolve(10.0, 1.0, 0, noon, noon, &pricing);
        // It pays the standard price until the demand of ten is met, then a
        // little less for each further one. It never stops buying.
        let mut prices = Vec::new();
        for sold in 0..80 {
            prices.push(quote(&Demand {
                unmet: start.unmet - f64::from(sold),
                ..start
            }));
        }
        assert!(prices[..10].iter().all(|&paid| paid == 800));
        assert_eq!(prices[10..13], [760, 722, 686]);
        assert!(prices[10..].windows(2).all(|pair| pair[1] <= pair[0]));
        assert_eq!(*prices.last().unwrap(), 150);
        // The next day starts with fresh demand at the standard price.
        let flooded = evolve(-70.0, 1.0, 80, noon, next_day, &pricing);
        assert_eq!((flooded.unmet, quote(&flooded)), (10.0, 800));
        // Nothing changes before the day is over.
        assert_eq!(
            evolve(3.0, 1.0, 0, noon, noon + 3_600_000, &pricing).unmet,
            3.0
        );
        // Without supply the price rises every day, up to the maximum.
        let after = |days: i64| quote(&evolve(10.0, 1.0, 0, noon, noon + days * DAY_MS, &pricing));
        assert_eq!([after(1), after(2), after(3)], [896, 992, 1088]);
        assert_eq!(after(400), 2500);
        // Once the demand is met again, it falls back towards the standard.
        let met = evolve(0.0, 2.0, 0, noon, next_day, &pricing);
        assert_eq!(quote(&met), 1200);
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
            price: 50_000,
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
        let (stock, unmet, multiplier, paid, policy): (i64, f64, f64, i64, String) = connection
            .query_row(
                "SELECT stock,unmet,multiplier,paid,policy FROM market_series
                 WHERE item_key='weapon1' AND tier=1",
                [],
                |row| {
                    Ok((
                        row.get(0)?,
                        row.get(1)?,
                        row.get(2)?,
                        row.get(3)?,
                        row.get(4)?,
                    ))
                },
            )
            .unwrap();
        assert_eq!(stock, 0);
        assert_eq!(unmet, 40.0);
        assert_eq!(multiplier, 1.0);
        assert_eq!(paid, 0);
        assert!(policy.starts_with(
            "{\"pricing\":{\"group\":\"weapon\",\"tier\":1,\"base\":50,\"min\":10,\"max\":150,\"dailyTarget\":40,\"growth\":0.005,\"revision\":0},\"rule\":{\"base_price\":50"
        ));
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
        assert_eq!(price, 50);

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

            let (stock, paid, policy): (i64, i64, String) = connection
                .query_row(
                    "SELECT stock,paid,policy FROM market_series
                     WHERE item_key='weapon1' AND tier=1 ORDER BY id DESC LIMIT 1",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            assert_eq!(stock, 1);
            assert_eq!(paid, price);
            assert!(policy.contains("\"dailyTarget\":40"));

            let (unmet, multiplier, velocity): (f64, f64, f64) = connection
                .query_row(
                    "SELECT unmet,multiplier,velocity FROM market_demand
                     WHERE item_key='weapon1' AND tier=1",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            assert_eq!(unmet, 39.0);
            assert_eq!(multiplier, 1.0);
            assert_eq!(velocity, 0.0);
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
        assert_eq!(dashboard.prices[0].offer, 50);
        assert_eq!(dashboard.prices[0].stock, 1);
        assert_eq!(dashboard.prices[0].demand, 39.0);
        assert_eq!(dashboard.prices[0].daily_target, 40);
        assert_eq!(dashboard.prices[0].floor, 10);
        assert_eq!(dashboard.prices[0].ceiling, 150);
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
        let (stock, unmet, multiplier, paid): (i64, f64, f64, i64) = connection
            .query_row(
                "SELECT stock,unmet,multiplier,paid FROM market_series
                 WHERE item_key='weapon1' AND tier=1 ORDER BY id DESC LIMIT 1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
            )
            .unwrap();
        assert_eq!(stock, 0);
        assert_eq!(unmet, 39.0);
        assert_eq!(multiplier, 1.0);
        assert_eq!(paid, 0);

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
        assert_eq!(base.daily_target, 40);

        let mut changed = base.clone();
        changed.daily_target = 80;
        changed.growth = 0.05;
        market.configure(&changed, resolve).unwrap();
        let updated = {
            let connection = store.connect().unwrap();
            market.settings(&connection).unwrap()["weapon1"].clone()
        };
        assert_eq!(updated.revision, 1);
        assert_eq!(updated.daily_target, 80);
        assert_eq!(updated.growth, 0.05);

        let error = market.configure(&base, resolve).unwrap_err().to_string();
        assert!(error.contains("This rule changed. Reload the rule before saving."));

        let mut invalid = updated.clone();
        invalid.min = 0;
        assert!(
            market
                .configure(&invalid, resolve)
                .unwrap_err()
                .to_string()
                .contains("Prices must be positive with minimum ≤ base ≤ maximum.")
        );
        let mut invalid = updated.clone();
        invalid.growth = f64::NAN;
        assert!(
            market
                .configure(&invalid, resolve)
                .unwrap_err()
                .to_string()
                .contains("Use a nonnegative daily target and a growth rate from 0 to 1000000.")
        );
        let mut invalid = updated.clone();
        invalid.tier = 7;
        assert!(
            market
                .configure(&invalid, resolve)
                .unwrap_err()
                .to_string()
                .contains("Unknown equipment group or tier.")
        );

        let connection = store.connect().unwrap();
        let (daily_target, revision): (i64, i64) = connection
            .query_row(
                "SELECT daily_target,revision FROM market_pricing WHERE category='weapon' AND tier=1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(daily_target, 80);
        assert_eq!(revision, 1);
        let rows: i64 = connection
            .query_row(
                "SELECT count(*) FROM market_series WHERE item_key='weapon1' AND tier=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert!(rows >= 2);
        let policy: String = connection
            .query_row(
                "SELECT policy FROM market_series WHERE item_key='weapon1' AND tier=1
                 ORDER BY id DESC LIMIT 1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert!(policy.contains("\"dailyTarget\":80"));
        assert!(policy.contains("\"revision\":1"));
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
                .complete_quest(quester, 0, snapshot, "intro", r#"{"kills":1}"#, 2, 500)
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
                .complete_quest(quester, 0, r#"{"gold":9}"#, "cave", "{}", 1, 700)
                .unwrap()
        );
        assert!(
            !store
                .complete_quest(quester, 1, r#"{"gold":9}"#, "missing", "{}", 1, 700)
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
