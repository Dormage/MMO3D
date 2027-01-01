//! What hunters know about monsters: how much a fight hurts, what it brings and
//! where they live. It comes from the dashboard, so edits there count as well.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::{Arc, LazyLock, RwLock};
use std::time::Duration;

use anyhow::Result;
use serde::Deserialize;

use crate::crafter;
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
/// The same against one that does not attack first. Nothing joins in, so it can
/// wait for full health and pick its moment.
const DARE: f64 = 0.7;
/// Hunters that go after a monster together.
pub const TEAM: usize = 4;
/// Health of a hero without gear.
const NAKED: f64 = 200.0;
/// Seconds a team needs to gather.
const MUSTER: f64 = 12.0;
/// Seconds to close in and land the first blow.
const CLOSING: f64 = 2.0;
/// Attacks that hit three times. The dashboard shows the power of one hit.
const TRIPLE: [&str; 2] = ["Triple Jab", "Impale"];
/// How much one fight changes what hunters expect of a monster.
const LESSON: f64 = 0.25;
/// The same against one that waits to be hit.
const AMBUSH: f64 = 0.5;
/// Away from home, this share of the monsters must leave it alone or be
/// ones it would survive. The rest it can walk around.
const SAFE: f64 = 0.7;
/// Seconds between two fights.
const SEARCH: f64 = 10.0;

#[derive(Debug, Clone)]
struct Beast {
    /// What fights with it really cost, compared to what its stats say. Poison
    /// and the like are not in the stats.
    lesson: f64,
    tier: i32,
    health: f64,
    /// Damage per second, skills included.
    damage: f64,
    /// Every skill once. Monsters start a fight with them.
    opening: f64,
    /// Special ingredient, its tier and the chance to get it.
    loot: Vec<(String, i32, f64)>,
    /// It never starts a fight, on any map.
    harmless: bool,
    /// Maps where it only hits back.
    calm: BTreeSet<String>,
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
        // Tools hit no harder than bare hands.
        let tool = |key: &str| trade::TRADES.iter().any(|it| it.tool == Some(key));
        let weapon = bag.slots.get("main_hand").filter(|it| !tool(&it.key));
        let tier = weapon.map_or(0, |item| item.tier.clamp(1, 6));
        Self {
            power: POWER[tier as usize],
            reach: tier.max(1) + STRETCH,
            health: f64::from(health),
            // The next map is enough until its gear is good.
            range: if tier < 3 { 1 } else { 2 },
        }
    }

    /// How hard it hits, per second.
    pub fn power(&self) -> f64 {
        self.power
    }

    /// The same hunter with others at its side, hitting this hard together.
    pub fn joined(self, power: f64) -> Self {
        Self { power, ..self }
    }
}

#[derive(Debug, Clone, Default)]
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
            Ok(mut guide) => {
                let mut current = GUIDE.write().unwrap();
                // Keep what the hunters learned.
                for (species, beast) in &mut guide.0 {
                    if let Some(old) = current.0.get(species) {
                        beast.lesson = old.lesson;
                    }
                }
                *current = Arc::new(guide);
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

/// Remember the health a fight with this monster cost. All hunters share it.
pub fn learn(species: &str, lost: f64, seconds: f64) {
    let mut guide = GUIDE.write().unwrap();
    if let Some(beast) = Arc::make_mut(&mut guide).0.get_mut(species) {
        beast.learn(lost, seconds);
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
    #[serde(default)]
    name: String,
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
    #[serde(default)]
    calm: BTreeSet<String>,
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

impl Blow {
    /// Damage of the whole attack.
    fn total(&self) -> f64 {
        let triple = TRIPLE.iter().any(|it| self.name.starts_with(it));
        self.power * if triple { 3.0 } else { 1.0 }
    }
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
            let opening = it.stats.skills.iter().map(Blow::total).sum();
            let skills = it.stats.skills.iter();
            let damage = rate(it.stats.basic.total(), pause)
                + skills
                    .map(|it| rate(it.total(), it.cooldown_ms))
                    .sum::<f64>();
            let loot = drops.remove(&it.species).map_or(Vec::new(), |it| it.items);
            let beast = Beast {
                lesson: 1.0,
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
                calm: it.calm,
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
    pub fn gain(
        &self,
        species: &str,
        map: &str,
        hunter: Hunter,
        book: &BTreeMap<i64, Order>,
    ) -> Option<f64> {
        let beast = self.0.get(species)?;
        Some(beast.gain(map, hunter, book))
    }

    /// What an hour of hunting this together brings each of a full team. Only
    /// for monsters that stand still until all are there, and that drop
    /// something a single hunter could not get.
    pub fn team_gain(
        &self,
        species: &str,
        map: &str,
        hunter: Hunter,
        book: &BTreeMap<i64, Order>,
    ) -> f64 {
        let Some(beast) = self.0.get(species) else {
            return 0.0;
        };
        if beast.loot.is_empty() || beast.harmless || !beast.calm.contains(map) {
            return 0.0;
        }
        let team = TEAM as f64;
        let joined = hunter.joined(hunter.power * team);
        let (fight, toll) = beast.cost(map, joined);
        if !beast.beatable(map, joined) {
            return 0.0;
        }
        let pause = toll / team / REST + SEARCH + MUSTER;
        beast.value(book) / team * 3600.0 / (fight + pause)
    }

    /// Whether this much power is enough for it.
    pub fn enough(&self, species: &str, map: &str, hunter: Hunter) -> bool {
        self.0
            .get(species)
            .is_some_and(|beast| beast.beatable(map, hunter))
    }

    /// The best a full team could do on a map.
    pub fn team_ground(&self, map: &str, hunter: Hunter, book: &BTreeMap<i64, Order>) -> f64 {
        self.living_on(map)
            .map(|(species, _)| self.team_gain(species, map, hunter, book))
            .fold(0.0, f64::max)
    }

    /// How likely hunters are to bring in a special ingredient of this tier.
    /// What they get with bare hands counts most, then what a good weapon allows.
    pub fn chance(&self, key: &str, tier: i32) -> f64 {
        let hunter = |weapon: usize| Hunter {
            power: POWER[weapon],
            reach: weapon.max(1) as i32 + STRETCH,
            health: NAKED,
            range: 1,
        };
        self.reached(key, tier, hunter(0)) + self.reached(key, tier, hunter(2)) * 0.3
    }

    /// The best chance to get it from anything the hunter can beat, alone or
    /// with others.
    fn reached(&self, key: &str, tier: i32, hunter: Hunter) -> f64 {
        let team = hunter.joined(hunter.power * TEAM as f64);
        let mut best: f64 = 0.0;
        for beast in self.0.values() {
            let reached = beast.maps.iter().any(|(map, count)| {
                let strength = if beast.calm.contains(map) {
                    team
                } else {
                    hunter
                };
                *count > 0 && beast.beatable(map, strength)
            });
            if reached {
                let drops = beast.loot.iter().filter(|it| it.0 == key && it.1 == tier);
                best = best.max(drops.map(|(_, _, chance)| chance).sum());
            }
        }
        best
    }

    fn living_on(&self, map: &str) -> impl Iterator<Item = (&String, &Beast)> {
        self.0
            .iter()
            .filter(move |(_, beast)| beast.maps.get(map).is_some_and(|count| *count > 0))
    }

    /// Whether it would survive this one with all of `others` joining in.
    pub fn survives<'a>(
        &self,
        species: &str,
        map: &str,
        others: impl Iterator<Item = &'a str>,
        hunter: Hunter,
    ) -> bool {
        let Some(prey) = self.0.get(species) else {
            return true;
        };
        let others = others.filter_map(|name| self.0.get(name));
        let others: Vec<&Beast> = others.filter(|it| !it.docile(map)).collect();
        let damage = |it: &Beast| it.damage * it.lesson;
        let mut hurting: f64 = damage(prey) + others.iter().map(|it| damage(it)).sum::<f64>();
        let opening: f64 = others.iter().map(|it| it.opening * it.lesson).sum();
        let mut toll = prey.opening * prey.lesson + opening + hurting * CLOSING;
        for beast in std::iter::once(&prey).chain(&others) {
            toll += hurting * beast.health / hunter.power;
            hurting -= damage(beast);
        }
        others.is_empty() || toll < hunter.health * MELEE
    }

    /// Whether a hunter can cross this map without dying to the first monster that
    /// notices it.
    pub fn crossable(&self, map: &str, hunter: Hunter) -> bool {
        self.danger(map, hunter) <= 1.0 - SAFE
    }

    /// The share of the monsters on a map that would attack this hunter and win.
    pub fn danger(&self, map: &str, hunter: Hunter) -> f64 {
        let (mut all, mut strong) = (0, 0);
        for beast in self.0.values() {
            let count = beast.maps.get(map).copied().unwrap_or(0);
            all += count;
            if !beast.docile(map) && beast.cost(map, hunter).1 >= hunter.health * MELEE {
                strong += count;
            }
        }
        f64::from(strong) / f64::from(all.max(1))
    }

    /// The best a map has for this hunter, 0 if everything there is too strong.
    pub fn ground(&self, map: &str, hunter: Hunter, book: &BTreeMap<i64, Order>) -> f64 {
        self.living_on(map)
            .map(|(_, beast)| beast.gain(map, hunter, book))
            .fold(0.0, f64::max)
    }
}

impl Beast {
    /// Whether it leaves people alone on this map until they hit it.
    fn docile(&self, map: &str) -> bool {
        self.harmless || self.calm.contains(map)
    }

    /// Seconds a fight with it takes, and the health it costs.
    fn cost(&self, map: &str, hunter: Hunter) -> (f64, f64) {
        let start = if self.docile(map) { AMBUSH } else { CLOSING };
        let fight = self.health / hunter.power + start;
        let toll = self.opening + self.damage * fight;
        (fight, toll * self.lesson)
    }

    fn learn(&mut self, lost: f64, seconds: f64) {
        // Nobody gets hit before the first second is over.
        let expected = self.opening + self.damage * (seconds - 1.0).max(0.5);
        let ratio = (lost / expected.max(1.0)).clamp(0.3, 5.0);
        self.lesson += (ratio - self.lesson) * LESSON;
    }

    fn beatable(&self, map: &str, hunter: Hunter) -> bool {
        let risk = if self.docile(map) { DARE } else { STAKE };
        self.tier <= hunter.reach && self.cost(map, hunter).1 <= hunter.health * risk
    }

    fn gain(&self, map: &str, hunter: Hunter, book: &BTreeMap<i64, Order>) -> f64 {
        if !self.beatable(map, hunter) {
            return 0.0;
        }
        let (fight, toll) = self.cost(map, hunter);
        self.value(book) * 3600.0 / (fight + toll / REST + SEARCH)
    }

    /// What one of them brings, in gold or what feels like it.
    fn value(&self, book: &BTreeMap<i64, Order>) -> f64 {
        let worth = |(key, tier, chance): &(String, i32, f64)| {
            let asked = book
                .values()
                .filter(|it| !it.sell && it.key == *key && it.tier == *tier)
                .map(|it| it.price as f64)
                .fold(crafter::sought(key, *tier, book), f64::max);
            let usual = market::special(*tier);
            let value = if asked > 0.0 {
                asked.max(usual) * WANTED
            } else {
                usual * RARE
            };
            value * chance
        };
        PLAIN + self.loot.iter().map(worth).sum::<f64>()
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
        assert_eq!(guide.gain("ogre", "mine", armed, &none), Some(0.0));
        assert_eq!(best("island", armed), 0.0);
        assert!(best("island", hunter(2, 560)) > 0.0);
        assert!(guide.gain("ogre", "mine", hunter(5, 1250), &none).unwrap() > 0.0);
        assert_eq!(guide.0["cobra"].loot.len(), 2);
        let alone =
            |names: &[&str]| guide.survives("cobra", "desert", names.iter().copied(), armed);
        assert!(alone(&[]) && alone(&["lamb"]));
        assert!(!alone(&["cobra", "cobra"]));
        // A monster that hits hard at once keeps people without armour away.
        assert!(!guide.crossable("desert", hunter(1, 200)) && guide.crossable("desert", armed));
        assert!(!guide.crossable("mine", armed) && guide.crossable("town", hunter(0, 200)));
        // Bosses are not in it at all.
        assert_eq!(guide.gain("kharoz", "desert", armed, &none), None);
    }

    #[test]
    fn a_team_beats_what_stands_still() {
        // A serpent as in Palegrave: it only hits back.
        let serpent = beast("serpent", "graveyard", 2, 60, 48)
            .replace("\"placed\"", "\"calm\":[\"graveyard\"],\"placed\"");
        let knell = beast("knell", "graveyard", 3, 500, 90).replace(":9}", ":2}");
        let gear = format!(r#"{{"monsters":[{serpent},{knell}]}}"#);
        let drops = r#"{"tables":{"serpent":{"items":[{"item":"serpent_rod","chance":0.4}]}}}"#;
        let guide = Guide::read(&gear, drops).unwrap();
        let none = BTreeMap::new();
        let naked = hunter(0, 200);
        assert_eq!(guide.ground("graveyard", naked, &none), 0.0);
        assert!(guide.crossable("graveyard", naked));
        assert!(guide.team_ground("graveyard", naked, &none) > 0.0);
        assert!(!guide.enough("serpent", "graveyard", naked.joined(16.0)));
        assert!(guide.enough("serpent", "graveyard", naked.joined(32.0)));
        // With good gear it does not need anybody.
        assert!(guide.ground("graveyard", hunter(2, 475), &none) > 0.0);
        assert!(guide.chance("serpent_rod", 2) > 0.0);
        assert_eq!(guide.chance("serpent_rod", 1), 0.0);
        // Anywhere else it attacks first.
        assert_eq!(guide.team_gain("serpent", "desert", naked, &none), 0.0);
    }

    #[test]
    fn hunters_learn_what_a_monster_really_costs() {
        let mut guide = guide();
        let armed = hunter(1, 420);
        let none = BTreeMap::new();
        assert!(guide.ground("desert", armed, &none) > 0.0);
        // Its poison hurts three times as much as its stats say.
        let cobra = guide.0.get_mut("cobra").unwrap();
        let usual = cobra.opening + cobra.damage * 3.0;
        for _ in 0..12 {
            cobra.learn(usual * 3.0, 4.0);
        }
        assert!(cobra.lesson > 2.5 && cobra.lesson <= 3.0);
        assert_eq!(guide.ground("desert", armed, &none), 0.0);
        let blow = |name: &str| Blow {
            name: name.to_string(),
            power: 20.0,
            cooldown_ms: 0.0,
        };
        assert_eq!(blow("Triple Jab T3").total(), 60.0);
        assert_eq!(blow("Flurry T2").total(), 20.0);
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
        // So is what a buyer's piece is made of, before any crafter asks for it.
        let staff = Order {
            id: 2,
            key: "s_staff".to_string(),
            tier: 2,
            count: 1,
            price: 1216,
            sell: false,
            mine: false,
        };
        let book = BTreeMap::from([(2, staff)]);
        assert!(crafter::sought("serpent_rod", 2, &book) > 400.0);
        assert_eq!(crafter::sought("serpent_rod", 1, &book), 0.0);
    }
}
