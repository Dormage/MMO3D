//! What hunters know about monsters: how much a fight hurts, what it brings and
//! where they live. It comes from the dashboard, so edits there count as well.

use std::collections::BTreeMap;
use std::sync::{Arc, LazyLock, RwLock};
use std::time::Duration;

use anyhow::Result;
use serde::Deserialize;

use crate::market;
use crate::orders;
use crate::trade;
use crate::wire::{Bag, Order};
use crate::worker::{BOSS_HEALTH, is_chest};

/// How often to look for edits.
const REFRESH: Duration = Duration::from_secs(300);
/// Damage per second with bare hands and with a weapon of each tier, skills
/// included. Rough, and a little low on purpose.
const POWER: [f64; 7] = [8.0, 24.0, 36.0, 52.0, 76.0, 105.0, 145.0];
/// Share of its health a hunter is ready to lose in one fight.
const STAKE: f64 = 0.45;
/// Share of its health it risks when several are likely to join in.
const MELEE: f64 = 0.7;
/// How many tiers above its weapon a monster may be.
const STRETCH: i32 = 2;
/// A random special ingredient, in the drop tables.
const ANY: &str = "any_special";
/// Gold and essence from any monster.
const PLAIN: f64 = 10.0;
/// How much more than its price a special ingredient is worth to a hunter.
/// Hardly any gear can be made without one.
const RARE: f64 = 15.0;
/// The same when a crafter is asking for it.
const WANTED: f64 = 60.0;
/// Health a hero gets back per second of rest.
const REST: f64 = 10.0;
/// Seconds to close in and land the first blow.
const CLOSING: f64 = 2.0;
/// Away from home, this share of the monsters that start fights must be ones it
/// would survive. The rest it can walk around.
const SAFE: f64 = 0.7;
/// Seconds between two fights.
const SEARCH: f64 = 10.0;

#[derive(Debug, Clone, Default)]
struct Beast {
    tier: i32,
    health: f64,
    /// Damage per second, skills included.
    damage: f64,
    /// Every skill once. Monsters start a fight with them.
    opening: f64,
    /// Special ingredient, its tier and the chance to get it.
    loot: Vec<(String, i32, f64)>,
    /// It never starts a fight.
    harmless: bool,
    /// How many live on each map.
    maps: BTreeMap<String, i32>,
}

/// What a hunter brings into a fight.
#[derive(Debug, Clone, Copy)]
pub struct Hunter {
    power: f64,
    reach: i32,
    health: f64,
    /// How many roads from home it dares to go.
    pub range: usize,
}

impl Hunter {
    pub fn new(bag: &Bag, health: i32) -> Self {
        let weapon = bag.slots.get("main_hand");
        let tier = weapon.map_or(0, |item| item.tier.clamp(1, 6));
        Self {
            power: POWER[tier as usize],
            reach: tier.max(1) + STRETCH,
            health: f64::from(health),
            // The next map is enough until its gear is good.
            range: if tier < 3 { 1 } else { 2 },
        }
    }
}

#[derive(Debug, Default)]
pub struct Guide(BTreeMap<String, Beast>);

static GUIDE: LazyLock<RwLock<Arc<Guide>>> = LazyLock::new(RwLock::default);

/// The latest one. Empty until the dashboard has answered.
pub fn current() -> Arc<Guide> {
    GUIDE.read().unwrap().clone()
}

/// Keep the guide up to date. Without a dashboard the old one stays.
pub async fn follow(dashboard: String) {
    loop {
        let wait = match fetch(&dashboard).await {
            Ok(guide) => {
                *GUIDE.write().unwrap() = Arc::new(guide);
                REFRESH
            }
            Err(error) => {
                println!("cannot read about the monsters: {error:#}");
                Duration::from_secs(20)
            }
        };
        tokio::time::sleep(wait).await;
    }
}

async fn fetch(dashboard: &str) -> Result<Guide> {
    let gear = orders::get(dashboard, "/api/monster-gear").await?;
    let drops = orders::get(dashboard, "/api/monster-drops").await?;
    Guide::read(&gear, &drops)
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Blow {
    power: f64,
    cooldown_ms: f64,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Stats {
    health: f64,
    interval_ms: f64,
    basic: Blow,
    skills: Vec<Blow>,
}

#[derive(Deserialize)]
struct Place {
    tier: i32,
}

#[derive(Deserialize)]
struct Animal {
    species: String,
    row: Place,
    stats: Stats,
    placed: BTreeMap<String, i32>,
    #[serde(default)]
    passive: bool,
}

#[derive(Deserialize)]
struct Animals {
    monsters: Vec<Animal>,
}

#[derive(Deserialize)]
struct Loot {
    item: String,
    tier: Option<i32>,
    chance: f64,
}

#[derive(Deserialize)]
struct Drops {
    items: Vec<Loot>,
}

#[derive(Deserialize)]
struct Tables {
    tables: BTreeMap<String, Drops>,
}

impl Guide {
    fn read(gear: &str, drops: &str) -> Result<Self> {
        let animals: Animals = serde_json::from_str(gear)?;
        let mut drops = serde_json::from_str::<Tables>(drops)?.tables;
        let beast = |it: Animal| {
            // Some swing without a fixed pause.
            let pause = if it.stats.interval_ms < 500.0 {
                2000.0
            } else {
                it.stats.interval_ms
            };
            let rate = |power: f64, pause: f64| power * 1000.0 / pause.max(500.0);
            let opening = it.stats.skills.iter().map(|it| it.power).sum();
            let skills = it.stats.skills.iter();
            let damage = rate(it.stats.basic.power, pause)
                + skills.map(|it| rate(it.power, it.cooldown_ms)).sum::<f64>();
            let loot = drops.remove(&it.species).map_or(Vec::new(), |it| it.items);
            let beast = Beast {
                tier: it.row.tier,
                health: it.stats.health,
                damage,
                opening,
                loot: loot
                    .into_iter()
                    .filter(|loot| loot.item == ANY || trade::is_special(&loot.item))
                    .map(|loot| {
                        let tier = loot.tier.unwrap_or(it.row.tier);
                        (loot.item, tier, loot.chance / 100.0)
                    })
                    .collect(),
                harmless: it.passive,
                maps: it.placed,
            };
            (it.species, beast)
        };
        let fair = |it: &Animal| !is_chest(&it.species) && it.stats.health <= BOSS_HEALTH.into();
        let animals = animals.monsters.into_iter().filter(fair);
        Ok(Self(animals.map(beast).collect()))
    }

    /// Whether it knows anything yet.
    pub fn is_empty(&self) -> bool {
        self.0.is_empty()
    }

    /// What an hour with this kind of monster is worth, or nothing if it is too
    /// strong. `None` for a monster the guide does not list.
    pub fn gain(&self, species: &str, hunter: Hunter, book: &BTreeMap<i64, Order>) -> Option<f64> {
        self.0.get(species).map(|it| it.gain(hunter, book))
    }

    /// Whether it would survive this one with all of `others` joining in.
    pub fn survives<'a>(
        &self,
        species: &str,
        others: impl Iterator<Item = &'a str>,
        hunter: Hunter,
    ) -> bool {
        let Some(prey) = self.0.get(species) else {
            return true;
        };
        let others = others.filter_map(|name| self.0.get(name));
        let others: Vec<&Beast> = others.filter(|it| !it.harmless).collect();
        let mut hurting: f64 = prey.damage + others.iter().map(|it| it.damage).sum::<f64>();
        let opening: f64 = others.iter().map(|it| it.opening).sum();
        let mut toll = prey.opening + opening + hurting * CLOSING;
        for beast in std::iter::once(&prey).chain(&others) {
            toll += hurting * beast.health / hunter.power;
            hurting -= beast.damage;
        }
        others.is_empty() || toll < hunter.health * MELEE
    }

    /// Whether a hunter can cross this map without dying to the first monster that
    /// notices it.
    pub fn crossable(&self, map: &str, hunter: Hunter) -> bool {
        let (mut all, mut weak) = (0, 0);
        for beast in self.0.values().filter(|it| !it.harmless) {
            let count = beast.maps.get(map).copied().unwrap_or(0);
            all += count;
            if beast.toll(hunter) < hunter.health * MELEE {
                weak += count;
            }
        }
        f64::from(weak) >= f64::from(all) * SAFE
    }

    /// The best a map has for this hunter, 0 if everything there is too strong.
    pub fn ground(&self, map: &str, hunter: Hunter, book: &BTreeMap<i64, Order>) -> f64 {
        self.0
            .values()
            .filter(|beast| beast.maps.get(map).is_some_and(|count| *count > 0))
            .map(|beast| beast.gain(hunter, book))
            .fold(0.0, f64::max)
    }
}

impl Beast {
    /// Health a fight with it costs.
    fn toll(&self, hunter: Hunter) -> f64 {
        self.opening + self.damage * (self.health / hunter.power + CLOSING)
    }

    fn gain(&self, hunter: Hunter, book: &BTreeMap<i64, Order>) -> f64 {
        let fight = self.health / hunter.power + CLOSING;
        let toll = self.toll(hunter);
        if self.tier > hunter.reach || toll > hunter.health * STAKE {
            return 0.0;
        }
        let worth = |(key, tier, chance): &(String, i32, f64)| {
            let asked = book
                .values()
                .filter(|it| !it.sell && it.key == *key && it.tier == *tier)
                .map(|it| it.price as f64)
                .fold(0.0, f64::max);
            let usual = market::special(*tier);
            let value = if asked > 0.0 {
                asked.max(usual) * WANTED
            } else {
                usual * RARE
            };
            value * chance
        };
        let value = PLAIN + self.loot.iter().map(worth).sum::<f64>();
        value * 3600.0 / (fight + toll / REST + SEARCH)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::wire::Item;

    fn beast(species: &str, map: &str, tier: i32, health: i32, hit: i32) -> String {
        let skill = if hit > 10 {
            r#"{"power":50,"cooldownMs":10000}"#
        } else {
            ""
        };
        format!(
            r#"{{"species":"{species}","row":{{"tier":{tier}}},"placed":{{"{map}":9}},
            "stats":{{"health":{health},"intervalMs":2000,"basic":{{"power":{hit},"cooldownMs":0}},
            "skills":[{skill}]}}}}"#
        )
    }

    fn guide() -> Guide {
        let monsters = [
            beast("lamb", "town", 1, 60, 10),
            beast("cobra", "desert", 1, 90, 32),
            beast("ogre", "mine", 3, 180, 220),
            beast("hart", "island", 4, 60, 10),
            beast("kharoz", "desert", 3, 8000, 100),
        ];
        let gear = format!(r#"{{"monsters":[{}]}}"#, monsters.join(","));
        let drops = r#"{"revision":1,"tables":{"lamb":{"items":[{"item":"knowledge_essence","chance":100}]},
            "cobra":{"items":[{"item":"razor_fang","chance":0.5},{"item":"any_special","tier":2,"chance":0.1}]}}}"#;
        Guide::read(&gear, drops).unwrap()
    }

    fn hunter(tier: i32, health: i32) -> Hunter {
        let mut bag = Bag::default();
        if tier > 0 {
            let item = Item {
                uid: 1,
                key: "mace".to_string(),
                tier,
                count: 1,
            };
            bag.slots.insert("main_hand".to_string(), item);
        }
        Hunter::new(&bag, health)
    }

    #[test]
    fn hunters_outgrow_the_animals_but_not_their_gear() {
        let guide = guide();
        let none = BTreeMap::new();
        let best = |map: &str, hunter: Hunter| guide.ground(map, hunter, &none);
        // Bare hands are only good for lambs.
        assert!(best("town", hunter(0, 200)) > 0.0);
        assert_eq!(best("desert", hunter(0, 200)), 0.0);
        let armed = hunter(1, 420);
        assert!(best("desert", armed) > 0.0);
        assert_eq!(guide.gain("ogre", armed, &none), Some(0.0));
        assert_eq!(best("island", armed), 0.0);
        assert!(best("island", hunter(2, 560)) > 0.0);
        assert!(guide.gain("ogre", hunter(5, 1250), &none).unwrap() > 0.0);
        assert_eq!(guide.0["cobra"].loot.len(), 2);
        let alone = |names: &[&str]| guide.survives("cobra", names.iter().copied(), armed);
        assert!(alone(&[]) && alone(&["lamb"]));
        assert!(!alone(&["cobra", "cobra"]));
        // A monster that hits hard at once keeps people without armour away.
        assert!(!guide.crossable("desert", hunter(1, 200)) && guide.crossable("desert", armed));
        assert!(!guide.crossable("mine", armed) && guide.crossable("town", hunter(0, 200)));
        // Bosses are not in it at all.
        assert_eq!(guide.gain("kharoz", armed, &none), None);
    }

    #[test]
    fn what_crafters_ask_for_is_worth_a_trip() {
        let guide = guide();
        let armed = hunter(1, 420);
        let bid = Order {
            id: 1,
            key: "razor_fang".to_string(),
            tier: 1,
            count: 1,
            price: 30,
            sell: false,
            mine: false,
        };
        let asked = BTreeMap::from([(1, bid)]);
        let gain = |book: &BTreeMap<i64, Order>| guide.ground("desert", armed, book);
        assert!(gain(&asked) > gain(&BTreeMap::new()));
        assert!(gain(&asked) > guide.ground("town", armed, &asked));
    }
}
