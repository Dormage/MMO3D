//! A bot that lives off one trade: bring something home, refine it, sell it.

use std::collections::BTreeMap;
use std::time::Duration;

use rand::rngs::StdRng;
use rand::seq::IndexedRandom;
use rand::{Rng, SeedableRng};
use tokio::time::Instant;

use crate::Activity;
use crate::chat::Voice;
use crate::client::{Act, Client, Stop};
use crate::crafter::Workshop;
use crate::gear::{self, Need, Outfit, Purchase};
use crate::guide::{self, Hunter};
use crate::hunter::Fight;
use crate::market::{self, Prices, STACK};
use crate::party;
use crate::persona::Persona;
use crate::trade::{Source, Trade};
use crate::trader::Load;
use crate::wire::{Bag, Order, Point, Road, Spot};

/// Service ids in town.
pub const AUCTIONEER: i32 = 104;
const BLACKSMITH: i32 = 107;
pub const BLACK_MARKET: i32 = 101;

/// Bag request numbers, as in `scripts/wire.gd`.
const PICKUP_NEARBY: u8 = 1;
const BUY: u8 = 7;
const DROP: u8 = 11;
const EQUIP: u8 = 14;
pub const AUCTION_EDIT: u8 = 17;
pub const AUCTION_CREATE: u8 = 18;
pub const AUCTION_CANCEL: u8 = 19;

/// Monsters with more health than this are bosses.
pub const BOSS_HEALTH: i32 = 600;
/// Unsold goods in the bag that make the bot stop working for a while.
const GLUT: i32 = 60;
/// Services and road portals work within 2.45 metres.
const ARM: f64 = 2.3;
/// Maps with an auctioneer, refineries, a bench and a blacksmith.
const CITIES: [&str; 2] = ["town", "desert"];
/// How long a place where the bot died stays off its list.
const FEAR: Duration = Duration::from_secs(600);
/// How long it waits before it orders more gear.
const PATIENCE: Duration = Duration::from_secs(240);
/// How much less a hunter likes a map for every road it takes to get there.
const ROAD: f64 = 0.8;
/// How many roads a team may go. Monsters that leave people alone are rare near
/// Greenmarch.
const EXPEDITION: usize = 3;
/// How many roads a detour around the most dangerous map may cost.
const DREAD: f64 = 2.5;
/// What every road costs a team. It stays there for many trips.
const MARCH: f64 = 0.95;
/// A hunter rests until it has this share of its health.
const RESTED: f64 = 0.85;
/// Share of its health at which it stops resting.
pub const WELL: f64 = 0.95;

/// The maps to cross on foot from `here` to `goal`, ending with `goal`. Every
/// step costs what `toll` says for the map it enters. Empty without a road.
fn route(roads: &[Road], here: u8, goal: u8, mut toll: impl FnMut(u8) -> f64) -> Vec<u8> {
    let tolls: BTreeMap<u8, f64> = roads.iter().map(|road| (road.to, toll(road.to))).collect();
    let mut open = vec![(0.0_f64, vec![here])];
    let mut seen = Vec::new();
    while let Some(best) = open
        .iter()
        .enumerate()
        .min_by(|(_, a), (_, b)| a.0.total_cmp(&b.0))
        .map(|(index, _)| index)
    {
        let (cost, path) = open.swap_remove(best);
        let last = path[path.len() - 1];
        if last == goal {
            return path[1..].to_vec();
        }
        if seen.contains(&last) {
            continue;
        }
        seen.push(last);
        for road in roads.iter().filter(|road| road.from == last) {
            let mut path = path.clone();
            path.push(road.to);
            open.push((cost + tolls[&road.to], path));
        }
    }
    Vec::new()
}

/// What people call a service, for the dashboard.
fn service_name(service: i32) -> &'static str {
    match service {
        BLACK_MARKET => "Black Market",
        102 => "crafting bench",
        AUCTIONEER => "auctioneer",
        BLACKSMITH => "blacksmith",
        109..=111 => "sawmill",
        112..=114 => "smelter",
        115..=117 => "essence refiner",
        _ => "service",
    }
}

/// Treasure chests are monsters to the server.
pub fn is_chest(species: &str) -> bool {
    species.starts_with("chest_")
}

/// What to do next, judged only from what the bot has.
#[derive(Debug, PartialEq, Eq)]
enum Task {
    /// Get this from the auction house.
    Buy(Purchase),
    /// Nobody sells it: order one there.
    Order(Purchase),
    /// Get this tool from the blacksmith.
    Forge(&'static str),
    /// Bag slot and place on the body.
    Wear(String, &'static str),
    Work,
    Refine,
    Sell,
    /// Nothing to work with, and nobody sells it for the gold it has.
    Broke,
}

/// Where things stand when it decides.
#[derive(Clone, Copy)]
struct Moment {
    /// What to bring home this trip.
    load: i32,
    /// Whether the shops are on this map.
    home: bool,
    /// The goods in the bag are what the auction house had no room for.
    offered: bool,
    /// It has not ordered any gear for a while.
    patient: bool,
}

fn next_task(
    bag: &Bag,
    book: &BTreeMap<i64, Order>,
    trade: &Trade,
    outfit: &Outfit,
    chance: gear::Chance,
    now: Moment,
) -> Task {
    let Moment { load, home, .. } = now;
    let hunter = trade.source == Source::Monsters;
    let raw = bag.count(trade.raw);
    let goods: i32 = if now.offered {
        0
    } else {
        trade.goods.iter().map(|key| bag.count(key)).sum()
    };
    // Something rare goes straight to the auction house: dying would lose it.
    let treasure = hunter && !now.offered && !bag.specials().is_empty();
    if raw >= load || (raw > 0 && (goods > 0 || treasure)) {
        return Task::Refine;
    }
    if goods > 0 || treasure {
        return Task::Sell;
    }
    if let Some((slot, place)) = outfit.to_wear(bag) {
        return Task::Wear(slot, place);
    }
    match outfit.need(bag, book, chance) {
        Some(Need::Buy(piece)) => return Task::Buy(piece),
        // Some monsters are weak enough for bare hands.
        Some(Need::Order(piece)) if hunter && now.patient => return Task::Order(piece),
        Some(Need::Order(_) | Need::Wait) if hunter => {
            // Meanwhile it looks for what the crafters need.
            if raw == 0
                && home
                && now.patient
                && let Some(piece) = outfit.raise(bag, book, chance)
            {
                return Task::Order(piece);
            }
            return Task::Work;
        }
        _ if !outfit.ready(bag) && raw > 0 => return Task::Refine,
        Some(Need::Forge(tool)) => return Task::Forge(tool),
        Some(Need::Order(piece)) => return Task::Order(piece),
        Some(Need::Wait) => return Task::Broke,
        None => {}
    }
    match outfit.upgrade(bag, book) {
        Some(piece) if raw == 0 && (home || outfit.exposed(bag)) => Task::Buy(piece),
        None if raw == 0 && home && now.patient => {
            let more = outfit.raise(bag, book, chance);
            let more = more.or_else(|| outfit.commission(bag, book, chance));
            more.map_or(Task::Work, Task::Order)
        }
        _ => Task::Work,
    }
}

/// Where a bot works and lives, as region codes.
#[derive(Clone, Copy)]
pub struct Settings {
    pub trade: &'static Trade,
    pub map: u8,
    pub home: u8,
    /// How much to bring home, instead of the bot's own habit.
    pub carry: Option<(i32, i32)>,
}

pub struct Worker<'a> {
    pub name: &'a str,
    pub persona: &'a Persona,
    pub client: Client,
    pub random: StdRng,
    pub trade: &'static Trade,
    pub outfit: Outfit,
    /// What to bring home this trip.
    pub load: i32,
    settings: Settings,
    activity: Activity,
    /// The maps still ahead on the way somewhere.
    way: Vec<u8>,
    prices: Prices,
    /// It was at the auctioneer since it last made something. Without this a
    /// bot with a full order and some left over went on selling forever.
    offered: bool,
    /// Region, place and time of recent trouble.
    feared: Vec<(u8, Point, Instant)>,
    /// Nodes and monsters that did not work out, until they may be tried again.
    pub skipped: BTreeMap<i64, Instant>,
    /// How readily it picks a fight with a kind of monster, from experience.
    pub respect: BTreeMap<String, f64>,
    /// How well hunting went on each map.
    pub luck: BTreeMap<u8, f64>,
    pub workshop: Workshop,
    pub cargo: Load,
    /// Where it hunts on this trip.
    ground: Option<u8>,
    /// When it last ordered gear.
    asked: Option<Instant>,
}

impl<'a> Worker<'a> {
    pub fn new(
        name: &'a str,
        persona: &'a Persona,
        client: Client,
        settings: Settings,
        activity: Activity,
    ) -> Self {
        let mut bot = Self {
            name,
            persona,
            client,
            random: StdRng::from_os_rng(),
            trade: settings.trade,
            outfit: Outfit::new(settings.trade, persona.taste),
            load: 0,
            settings,
            activity,
            way: Vec::new(),
            prices: Prices::default(),
            offered: false,
            feared: Vec::new(),
            skipped: BTreeMap::new(),
            respect: BTreeMap::new(),
            luck: BTreeMap::new(),
            workshop: Workshop::default(),
            cargo: Load::default(),
            ground: None,
            asked: None,
        };
        bot.client.chat.voice = Some(Voice {
            name: name.to_string(),
            job: settings.trade.job,
            craft: settings.trade.craft,
            place: crate::PLACES[usize::from(settings.map) - 1],
        });
        bot.plan_load();
        bot
    }

    pub fn say(&self, text: impl std::fmt::Display) {
        let text = text.to_string();
        println!("[{}] {text}", self.name);
        *self.activity.lock().unwrap() = text;
    }

    /// Bots differ in how much they carry, and vary it from trip to trip.
    fn plan_load(&mut self) {
        let usual = f64::from(self.persona.load) * self.trade.share;
        let (low, high) = self
            .settings
            .carry
            .unwrap_or(((usual * 0.67) as i32, (usual * 1.33) as i32));
        self.load = self.random.random_range(low..=high);
        self.ground = None;
    }

    /// What it brings into a fight.
    pub fn strength(&self) -> Hunter {
        let view = &self.client.view;
        Hunter::new(&view.bag, view.health().max)
    }

    /// The map to work on. Gatherers stay where the dashboard put them. A hunter
    /// looks for the best prey its gear can handle, there or near home.
    fn workplace(&mut self) -> u8 {
        let assigned = self.settings.map;
        if self.trade.source != Source::Monsters {
            return assigned;
        }
        if let Some(ground) = self.ground {
            return ground;
        }
        let guide = guide::current();
        let view = &self.client.view;
        if guide.is_empty() || view.roads.is_empty() || view.health().max <= 0 {
            return assigned;
        }
        let strength = self.strength();
        let ground = self.best_ground(strength, true);
        self.ground = Some(ground);
        if let Some(voice) = &mut self.client.chat.voice {
            voice.place = crate::PLACES[usize::from(ground) - 1];
        }
        ground
    }

    /// Where hunting pays best for somebody this strong, alone or in a team.
    fn best_ground(&mut self, strength: Hunter, team: bool) -> u8 {
        let guide = guide::current();
        // From the city it uses now, so a hunter stays where the prey is.
        let home = self.city();
        let view = &self.client.view;
        let hunts: Vec<(u8, usize, f64)> = (1..)
            .zip(crate::REGIONS)
            .filter_map(|(map, name)| {
                let roads = route(&view.roads, home, map, |_| 1.0).len();
                let open = map == home || (roads > 0 && guide.crossable(name, strength));
                let luck = self.luck.get(&map).copied().unwrap_or(1.0);
                let alone = guide.ground(name, strength, &view.book);
                let mut together = 0.0;
                if team && roads <= EXPEDITION {
                    // Go where others already look for company.
                    let others = party::planned(self.name, map);
                    let company = (1.0 + others as f64 * 0.5).min(3.0);
                    together = guide.team_ground(name, strength, &view.book) * company;
                }
                // A team map counts as near, however far it is.
                let far = if together > alone { 0 } else { roads };
                let way = |toll: f64| toll.powi(roads as i32);
                let odds = (alone * way(ROAD)).max(together * way(MARCH)) * luck;
                (open && odds > 0.0).then_some((map, far, odds))
            })
            .collect();
        // Someone with nothing to hunt near home goes as far as it takes.
        let nearest = hunts.iter().map(|(_, roads, _)| *roads).min().unwrap_or(0);
        let range = strength.range.max(nearest);
        let options: Vec<(u8, f64)> = hunts
            .into_iter()
            .filter(|(_, roads, _)| *roads <= range)
            .map(|(map, _, odds)| (map, odds))
            .collect();
        let choice = options.choose_weighted(&mut self.random, |(_, odds)| *odds);
        let ground = choice.map_or(home, |(map, _)| *map);
        let map = crate::REGIONS[usize::from(ground) - 1];
        let book = &self.client.view.book;
        let company = team && guide.team_ground(map, strength, book) > 0.0;
        party::plan(self.name, company.then_some(ground));
        ground
    }

    /// Where it refines, sells and shops. A hunter far from home uses the nearest
    /// city: the auction house is the same everywhere.
    fn city(&self) -> u8 {
        let home = self.settings.home;
        if self.trade.source != Source::Monsters {
            return home;
        }
        let view = &self.client.view;
        let roads = |city: u8| {
            if city == view.region {
                return 0;
            }
            match route(&view.roads, view.region, city, |_| 1.0).len() {
                0 => usize::MAX,
                roads => roads,
            }
        };
        let cities = CITIES.iter().filter_map(|name| crate::region_code(name));
        cities
            .min_by_key(|city| (roads(*city), *city != home))
            .filter(|city| roads(*city) < usize::MAX)
            .unwrap_or(home)
    }

    /// Where somebody without a tool can earn a few coins.
    fn coin_ground(&mut self) -> u8 {
        if guide::current().is_empty() || self.client.view.roads.is_empty() {
            return self.settings.home;
        }
        // It keeps to one place until it has the gold.
        if let Some(ground) = self.ground {
            return ground;
        }
        let strength = self.strength();
        let ground = self.best_ground(strength, false);
        self.ground = Some(ground);
        ground
    }

    /// Look for another place to hunt.
    pub fn move_on(&mut self) {
        self.ground = None;
    }

    /// Whether it has the health for another fight.
    pub fn rested(&self) -> bool {
        let least = self.persona.caution + 0.3;
        self.client.view.share()
            >= match self.trade.source {
                Source::Monsters => least.max(RESTED),
                _ => least,
            }
            .min(0.85)
    }

    /// Play until the connection breaks.
    pub async fn run(&mut self) -> anyhow::Error {
        // Look around first: the offers arrive a moment after the bot does.
        let look = self
            .client
            .until(Duration::from_secs(5), |view| view.informed);
        if let Err(Stop::Lost(error)) = look.await {
            return error;
        }
        loop {
            self.client.calm();
            let result = self.work().await;
            let Err(stop) = result else { continue };
            self.client.alert = false;
            let result = match stop {
                Stop::Lost(error) => return error,
                Stop::Dead => self.recover().await,
                Stop::Hurt => self.defend().await,
            };
            match result {
                Ok(()) => {}
                Err(Stop::Lost(error)) => return error,
                // Died while defending: the next round notices.
                Err(_) => {
                    if let Err(Stop::Lost(error)) = self.recover().await {
                        return error;
                    }
                }
            }
        }
    }

    async fn work(&mut self) -> Act<()> {
        let view = &self.client.view;
        let city = self.city();
        let home = view.region == city;
        if self.delivering() {
            return self.deliver().await;
        }
        let guide = guide::current();
        let task = next_task(
            &view.bag,
            &view.book,
            self.trade,
            &self.outfit,
            &|key, tier| guide.chance(key, tier),
            Moment {
                load: self.load,
                home,
                offered: self.offered,
                patient: self.asked.is_none_or(|at| at.elapsed() > PATIENCE),
            },
        );
        let place = match task {
            Task::Work => self.workplace(),
            Task::Wear(..) => view.region,
            Task::Broke => self.coin_ground(),
            _ => city,
        };
        if self.client.view.region != place {
            return self.travel(place).await;
        }
        if task == Task::Work && !self.rested() {
            self.say("catching breath");
            return self.heal().await;
        }
        match task {
            Task::Buy(piece) => self.buy(piece).await,
            Task::Order(piece) => {
                self.asked = Some(Instant::now());
                self.buy(piece).await
            }
            Task::Forge(tool) => self.forge(tool).await,
            Task::Wear(slot, place) => self.wear(&slot, place).await,
            Task::Work => match self.trade.source {
                Source::Nodes(kind) => self.gather(kind).await,
                Source::Monsters => self.hunt().await,
                Source::Bench => self.craft().await,
                Source::Market => self.bargain().await,
            },
            Task::Refine => self.refine().await,
            Task::Sell => self.sell().await,
            Task::Broke => self.earn_coins().await,
        }
    }

    pub async fn hesitate(&mut self, seconds: f64) -> Act<()> {
        let time = self.persona.hesitate(&mut self.random, seconds);
        self.client.pause(time).await
    }

    /// Stand around, now and then taking a few steps.
    pub async fn rest(&mut self, seconds: f64) -> Act<()> {
        let end = Instant::now() + self.persona.hesitate(&mut self.random, seconds);
        while Instant::now() < end {
            let left = end - Instant::now();
            let time = self.persona.hesitate(&mut self.random, 12.0).min(left);
            self.client.pause(time).await?;
            if self.random.random_bool(0.4) {
                let near = self.beside(self.client.view.position, 4.0);
                self.client.click(near).await?;
            }
        }
        Ok(())
    }

    fn beside(&mut self, point: Point, metres: f64) -> Point {
        let mut shift = || (self.random.random_range(-metres..metres) * 1000.0) as i32;
        Point {
            x: point.x + shift(),
            z: point.z + shift(),
            ..point
        }
    }

    /// Click a spot and wait to arrive within `near` metres of it.
    async fn go(&mut self, target: Point, near: f64) -> Act<bool> {
        if self.client.view.position.distance(target) <= near {
            return Ok(true);
        }
        if !self.client.click(target).await? {
            return Ok(false);
        }
        let started = Instant::now();
        loop {
            let arrived = self
                .client
                .until(Duration::from_secs(1), |view| {
                    view.position.distance(target) <= near
                })
                .await?;
            if arrived {
                return Ok(true);
            }
            let walked = started.elapsed();
            if !self.client.view.moving && walked > Duration::from_secs(2)
                || walked > Duration::from_secs(180)
            {
                return Ok(false);
            }
        }
    }

    /// Walk like a person: rarely the straight line, never the same spot.
    pub async fn walk(&mut self, target: Point, near: f64) -> Act<bool> {
        let from = self.client.view.position;
        let distance = from.distance(target);
        if distance > 25.0 && self.random.random_bool(self.persona.wander) {
            let part = self.random.random_range(0.3..0.7);
            let between = |a: i32, b: i32| a + (f64::from(b - a) * part) as i32;
            let middle = Point {
                x: between(from.x, target.x),
                y: between(from.y, target.y),
                z: between(from.z, target.z),
            };
            let detour = self.beside(middle, (distance * 0.2).min(14.0));
            // A blocked detour just means the direct way.
            self.go(detour, 3.0).await?;
        }
        for spread in [near * 0.6, near * 0.3, 0.0] {
            let spot = if spread > 0.0 {
                self.beside(target, spread)
            } else {
                target
            };
            if self.go(spot, near * 0.35).await?
                || self.client.view.position.distance(target) <= near
            {
                return Ok(true);
            }
        }
        Ok(false)
    }

    /// Walk to the next map on the way to `goal`. Bots use the roads and never
    /// the teleporters in the towns, which are there for testing.
    pub async fn travel(&mut self, goal: u8) -> Act<()> {
        let here = self.client.view.region;
        let on_the_way = self.way.last() == Some(&goal);
        if let Some(at) = self.way.iter().position(|map| *map == here) {
            self.way.drain(..=at);
        }
        let known = |way: &[u8], roads: &[Road]| {
            way.first()
                .is_some_and(|next| roads.iter().any(|it| (it.from, it.to) == (here, *next)))
        };
        if !on_the_way || !known(&self.way, &self.client.view.roads) {
            self.forget_old_trouble();
            let feared: Vec<u8> = self.feared.iter().map(|(region, _, _)| *region).collect();
            let (guide, strength) = (guide::current(), self.strength());
            let random = &mut self.random;
            // Mostly the shortest way, or around a map where it was killed or that is
            // full of monsters too strong for it.
            self.way = route(&self.client.view.roads, here, goal, |map| {
                let trouble = map != goal && feared.contains(&map);
                let name = crate::REGIONS[usize::from(map) - 1];
                let danger = guide.danger(name, strength) * DREAD;
                random.random_range(1.0..1.45) + danger + if trouble { 1.2 } else { 0.0 }
            });
        }
        let place = |region: u8| crate::PLACES[usize::from(region) - 1];
        let Some(region) = self.way.first().copied() else {
            self.say(format!("knows no road to {}", place(goal)));
            return self.rest(30.0).await;
        };
        self.say(if region == goal {
            format!("walking to {}", place(goal))
        } else {
            format!("walking to {} through {}", place(goal), place(region))
        });
        let gate = self
            .client
            .view
            .roads
            .iter()
            .find(|road| (road.from, road.to) == (here, region))
            .map(|road| road.spot);
        let Some(gate) = gate else {
            return Ok(());
        };
        self.set_out().await?;
        if !self.stand_at(gate).await? {
            self.say(format!("could not reach the road to {}", place(region)));
            // Try another way next time.
            self.way.clear();
            return self.hesitate(5.0).await;
        }
        self.hesitate(1.5).await?;
        // Trees have new ids over there.
        self.skipped.clear();
        if let Err(message) = self.client.travel(region).await? {
            self.say(format!("could not travel: {message}"));
            return self.hesitate(5.0).await;
        }
        self.hesitate(2.0).await
    }

    /// Get ready for a long walk: recover in the safe ring of the portal it came
    /// through, then run and do not stop for anything. Few monsters are as fast
    /// as a hero, but whoever stands and fights soon has a crowd around.
    pub async fn set_out(&mut self) -> Act<()> {
        let view = &self.client.view;
        let safe = view
            .refuge(AUCTIONEER)
            .is_some_and(|spot| view.position.distance(spot) < 4.0);
        if safe && view.share() < 0.85 {
            self.say("catching breath before the next stretch");
            self.heal().await?;
        }
        self.client.alert = false;
        Ok(())
    }

    /// Walk up to something until it is within reach.
    async fn stand_at(&mut self, spot: Spot) -> Act<bool> {
        for _ in 0..25 {
            self.walk(spot.stand, 1.0).await?;
            if self.client.view.position.distance(spot.site) > ARM {
                self.go(spot.stand, 0.2).await?;
            }
            // The last steps can still lead out of reach.
            self.client
                .until(Duration::from_secs(3), |view| !view.moving)
                .await?;
            if self.client.view.position.distance(spot.site) <= ARM {
                return Ok(true);
            }
            if self.other_side(spot.site).await? {
                return Ok(true);
            }
            if !self.approach(spot.stand).await? {
                return Ok(false);
            }
        }
        Ok(false)
    }

    /// Walk up to something from any side. A bench can block the way to the
    /// place in front of it.
    async fn other_side(&mut self, site: Point) -> Act<bool> {
        let first = self.random.random_range(0..8);
        for side in 0..8 {
            let angle = f64::from(first + side) * std::f64::consts::FRAC_PI_4;
            let spot = Point {
                x: site.x + (angle.cos() * 1700.0) as i32,
                z: site.z + (angle.sin() * 1700.0) as i32,
                ..site
            };
            if self.go(spot, 0.5).await? && self.client.view.position.distance(site) <= ARM {
                return Ok(true);
            }
        }
        Ok(false)
    }

    /// Get closer to a place that is too far for one click: the server
    /// refuses very long walks.
    async fn approach(&mut self, target: Point) -> Act<bool> {
        let here = self.client.view.position;
        let trail = &self.client.view.trail;
        let known = trail
            .first()
            .is_some_and(|start| start.distance(target) < here.distance(target) * 0.5);
        if known {
            // Go back the way it came.
            for back in [7, 4, 2] {
                let trail = &self.client.view.trail;
                let Some(mark) = trail.len().checked_sub(back + 1).map(|at| trail[at]) else {
                    continue;
                };
                if self.go(mark, 3.0).await? {
                    return Ok(true);
                }
            }
        }
        // Feel the way: roughly there first, then further to the sides.
        let straight = f64::from(target.z - here.z).atan2(f64::from(target.x - here.x));
        for spread in [0.3, 0.6, 1.0, 1.4, 1.8, 2.2] {
            let angle = straight + self.random.random_range(-spread..=spread);
            let step = self.random.random_range(15.0..40.0_f64) * 1000.0;
            let spot = Point {
                x: here.x + (angle.cos() * step) as i32,
                z: here.z + (angle.sin() * step) as i32,
                ..here
            };
            if self.go(spot, 3.0).await? {
                return Ok(true);
            }
        }
        Ok(false)
    }

    /// Walk to a service and hesitate as if opening its window.
    pub async fn visit(&mut self, service: i32) -> Act<bool> {
        let Some(spot) = self.client.view.services.get(&service).copied() else {
            let map = crate::REGIONS[usize::from(self.client.view.region) - 1];
            self.say(format!("there is no {} in {map}", service_name(service)));
            self.rest(30.0).await?;
            return Ok(false);
        };
        if !self.stand_at(spot).await? {
            self.say(format!("could not reach the {}", service_name(service)));
            self.hesitate(5.0).await?;
            return Ok(false);
        }
        self.hesitate(1.5).await?;
        Ok(true)
    }

    /// Buy a piece to wear, or order it if nobody sells one.
    async fn buy(&mut self, piece: Purchase) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        // Its other orders can stay as long as the gold is there.
        let short = self.client.view.bag.gold < piece.price;
        let old: Vec<i64> = gear::own_bids(&self.client.view.book)
            .filter(|order| short || self.outfit.rivals(&order.key, &piece.key))
            .map(|order| order.id)
            .collect();
        for id in old {
            self.cancel(id).await?;
        }
        let name = piece.key.replace('_', " ");
        let gold = self.client.view.bag.gold;
        match self.bid(&piece.key, piece.tier, 1, piece.price).await? {
            Ok(()) => {
                self.client.pause(Duration::from_millis(500)).await?;
                let left = self.client.view.bag.gold;
                if self.client.view.bag.count(&piece.key) > 0 {
                    self.say(format!("bought {name}, {left} gold left"));
                } else if left < gold {
                    self.say(format!("ordered {name} for {} gold", piece.price));
                }
                self.hesitate(1.0).await
            }
            Err(message) => {
                self.say(format!("could not buy {name}: {message}"));
                self.rest(15.0).await
            }
        }
    }

    /// Buy a plain tool from the blacksmith.
    async fn forge(&mut self, tool: &'static str) -> Act<()> {
        let free: i64 = self.client.view.bag.gold;
        if free < gear::TOOL_PRICE {
            // The rest of its gold is in orders for other gear.
            let bids = gear::own_bids(&self.client.view.book);
            let bids: Vec<i64> = bids.map(|order| order.id).collect();
            if self.visit(AUCTIONEER).await? {
                for id in bids {
                    self.cancel(id).await?;
                }
            }
            return Ok(());
        }
        if !self.visit(BLACKSMITH).await? {
            return Ok(());
        }
        let bought = self
            .client
            .bag(BUY, |body| {
                body.i32(BLACKSMITH).text("").text(tool).text("")
            })
            .await?;
        let name = tool.replace('_', " ");
        match bought {
            Ok(()) => {
                let gold = self.client.view.bag.gold;
                self.say(format!(
                    "bought {name} from the blacksmith, {gold} gold left"
                ));
                self.hesitate(1.0).await
            }
            Err(message) => {
                self.say(format!("could not buy {name}: {message}"));
                self.rest(15.0).await
            }
        }
    }

    /// Offer old gear that something better replaced.
    async fn clear_out(&mut self) -> Act<()> {
        for slot in self.outfit.spare(&self.client.view.bag) {
            let view = &self.client.view;
            let Some(item) = view.bag.slots.get(&slot).cloned() else {
                continue;
            };
            let usual = crate::crafter::usual_cost(&item.key, item.tier);
            let cheapest = view
                .book
                .values()
                .filter(|it| it.sell && it.key == item.key && it.tier == item.tier)
                .map(|it| it.price)
                .min();
            let price = cheapest
                .unwrap_or(i64::MAX)
                .min((usual * 1.1) as i64)
                .max(1);
            let listed = self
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
            let name = item.key.replace('_', " ");
            match listed {
                Ok(()) => self.say(format!("offers its old {name} for {price}")),
                Err(message) => self.say(format!("could not list {name}: {message}")),
            }
            self.hesitate(1.2).await?;
        }
        Ok(())
    }

    /// Offer to buy something. The auction house fills it at once from
    /// cheaper offers, at their price.
    pub async fn bid(
        &mut self,
        key: &str,
        tier: i32,
        count: i32,
        price: i64,
    ) -> Act<Result<(), String>> {
        self.client
            .bag(AUCTION_CREATE, |body| {
                body.text("")
                    .i64(0)
                    .text(key)
                    .i32(tier)
                    .u8(0)
                    .i32(count)
                    .i32(price as i32)
            })
            .await
    }

    /// Take one of its orders off the auction house.
    pub async fn cancel(&mut self, id: i64) -> Act<bool> {
        let done = self
            .client
            .bag(AUCTION_CANCEL, |body| body.i32(id as i32))
            .await?;
        if let Err(message) = &done {
            self.say(format!("could not withdraw an order: {message}"));
        }
        self.hesitate(1.0).await?;
        Ok(done.is_ok())
    }

    async fn wear(&mut self, slot: &str, place: &str) -> Act<()> {
        let Some(item) = self.client.view.bag.slots.get(slot).cloned() else {
            return Ok(());
        };
        let worn = self
            .client
            .bag(EQUIP, |body| body.text(slot).text(place).i64(item.uid))
            .await?;
        if let Err(message) = worn {
            self.say(format!("could not wear {}: {message}", item.key));
            self.hesitate(5.0).await?;
        }
        Ok(())
    }

    pub fn forget_old_trouble(&mut self) {
        let now = Instant::now();
        self.feared.retain(|(_, _, since)| since.elapsed() < FEAR);
        self.skipped.retain(|_, until| *until > now);
    }

    /// Places on this map where it had trouble lately.
    pub fn feared_here(&self) -> Vec<Point> {
        self.feared
            .iter()
            .filter(|(region, _, _)| *region == self.client.view.region)
            .map(|(_, point, _)| *point)
            .collect()
    }

    /// Stay away from here for a while.
    fn fear(&mut self) {
        let view = &self.client.view;
        self.feared
            .push((view.region, view.position, Instant::now()));
    }

    pub fn skip(&mut self, target: i64) {
        let pause = Duration::from_secs(self.random.random_range(20..60));
        self.skipped.insert(target, Instant::now() + pause);
    }

    /// Pick up what fell on the ground: its own trade's goods, or anything.
    pub async fn collect(&mut self, anything: bool) -> Act<()> {
        let raw = self.trade.raw;
        let on_ground = |bag: &Bag| {
            bag.drops
                .values()
                .find(|drop| {
                    let wanted = |key: &str| key == raw || crate::trade::is_special(key);
                    anything || drop.item.as_ref().is_some_and(|item| wanted(&item.key))
                })
                .map(|drop| drop.point)
        };
        self.client
            .until(Duration::from_secs(3), |view| {
                on_ground(&view.bag).is_some()
            })
            .await?;
        for _ in 0..3 {
            let Some(point) = on_ground(&self.client.view.bag) else {
                return Ok(());
            };
            self.hesitate(0.6).await?;
            self.go(point, 2.0).await?;
            let rare = self.client.view.bag.specials().len();
            let picked = self.client.bag(PICKUP_NEARBY, |body| body).await?;
            let found = self.client.view.bag.specials();
            if found.len() > rare {
                // Take it to the auction house at once.
                self.offered = false;
                let names: Vec<String> = found
                    .iter()
                    .map(|(key, tier)| format!("{} T{tier}", key.replace('_', " ")))
                    .collect();
                self.say(format!("found {}", names.join(", ")));
            }
            if let Err(message) = picked {
                self.say(format!("could not pick up the loot: {message}"));
                self.hesitate(1.0).await?;
            }
        }
        Ok(())
    }

    async fn refine(&mut self) -> Act<()> {
        self.say(format!(
            "taking {} {} home to refine",
            self.client.view.bag.count(self.trade.raw),
            self.trade.plural
        ));
        let station = if self.random.random_bool(0.7) {
            self.persona.station
        } else {
            self.random.random_range(0..self.trade.stations.len())
        };
        let station = self.trade.stations[station];
        if !self.visit(station).await? {
            return Ok(());
        }
        while self.client.view.bag.count(self.trade.raw) > 0 {
            let action = self.trade.refine;
            let refined = self.client.bag(action, |body| body.i32(station)).await?;
            match refined {
                Ok(()) => {
                    self.offered = false;
                    let extra = self.persona.hesitate(&mut self.random, 0.4);
                    self.client.pause(Duration::from_secs(2) + extra).await?;
                }
                Err(message) if message == "Refining is still in progress." => {
                    self.hesitate(0.5).await?;
                }
                Err(message) => {
                    self.say(format!("could not refine: {message}"));
                    return self.hesitate(5.0).await;
                }
            }
        }
        self.say(format!("refined the {}", self.trade.plural));
        Ok(())
    }

    async fn sell(&mut self) -> Act<()> {
        if !self.visit(AUCTIONEER).await? {
            return Ok(());
        }
        for (key, tier) in self.trade.goods.iter().zip(1..) {
            self.list(key, tier).await?;
        }
        for (key, tier) in self.client.view.bag.specials() {
            self.list(&key, tier).await?;
        }
        self.clear_out().await?;
        self.plan_load();
        let unsold: i32 = self
            .trade
            .goods
            .iter()
            .map(|key| self.client.view.bag.count(key))
            .sum();
        self.offered = true;
        // The rest comes along until the next visit.
        if unsold >= GLUT {
            self.say(format!("nothing sells, {unsold} materials left over"));
            self.rest(60.0).await?;
            return self.discard().await;
        }
        Ok(())
    }

    /// Throw away what fills the bag: more than one stack of a material, with
    /// another one on sale already.
    async fn discard(&mut self) -> Act<()> {
        for key in self.trade.goods {
            while self.client.view.bag.count(key) > STACK {
                let stack = self
                    .client
                    .view
                    .bag
                    .carried()
                    .filter(|(_, item)| item.key == *key)
                    .min_by_key(|(_, item)| item.count)
                    .map(|(slot, item)| (slot.clone(), item.uid, item.count));
                let Some((slot, uid, count)) = stack else {
                    break;
                };
                let dropped = self
                    .client
                    .bag(DROP, |body| body.text(&slot).i64(uid))
                    .await?;
                if let Err(message) = dropped {
                    self.say(format!("could not throw away {key}: {message}"));
                    break;
                }
                self.say(format!("threw away {count} {key} nobody buys"));
                self.hesitate(1.0).await?;
            }
        }
        Ok(())
    }

    /// Keep one order per material and top it up.
    async fn list(&mut self, key: &str, tier: i32) -> Act<()> {
        let view = &self.client.view;
        let order = view
            .book
            .values()
            .find(|order| order.mine && order.sell && order.key == key && order.tier == tier)
            .cloned();
        let listed = order.as_ref().map_or(0, |order| order.count);
        let carried = view
            .bag
            .carried()
            .find(|(_, item)| item.key == key && item.tier == tier)
            .map(|(slot, item)| (slot.clone(), item.clone()));
        if order.is_none() && carried.is_none() {
            return Ok(());
        }
        let ask = self.prices.ask(key, tier, listed, self.persona.greed);
        let price = market::against(ask, key, tier, self.client.view.book.values());
        let price = market::rare(price, key, tier, self.client.view.book.values());
        let result = match (order, carried) {
            (Some(order), _) => {
                let count = (listed + self.client.view.bag.count_tier(key, tier)).min(STACK);
                if count == listed && price == order.price {
                    self.prices.listed(key, tier, listed);
                    return Ok(());
                }
                let edited = self
                    .client
                    .bag(AUCTION_EDIT, |body| {
                        body.i32(order.id as i32).i32(price as i32).i32(count)
                    })
                    .await?;
                edited.map(|()| count)
            }
            (None, Some((slot, item))) => {
                let created = self
                    .client
                    .bag(AUCTION_CREATE, |body| {
                        body.text(&slot)
                            .i64(item.uid)
                            .text(key)
                            .i32(tier)
                            .u8(1)
                            .i32(item.count)
                            .i32(price as i32)
                    })
                    .await?;
                created.map(|()| item.count)
            }
            (None, None) => return Ok(()),
        };
        match result {
            Ok(count) => {
                self.prices.listed(key, tier, count);
                self.say(format!("offers {count} {key} for {price} each"));
            }
            Err(message) => self.say(format!("could not list {key}: {message}")),
        }
        self.hesitate(1.2).await
    }

    /// Hit back at monsters while healthy, otherwise run for town.
    async fn defend(&mut self) -> Act<()> {
        self.hesitate(0.4).await?;
        let Some(first) = self.client.view.attackers().first().copied() else {
            // An arrow can be faster than the news of who shot it. A hunter
            // minds that only when it starts to hurt.
            if self.trade.source == Source::Monsters && self.client.view.share() > 0.7 {
                return Ok(());
            }
            // No monster is after it, so a player or an old wound is.
            return self.flee().await;
        };
        match self.fight(first, true).await? {
            Fight::Won => self.after_fight().await,
            Fight::Losing | Fight::Pointless => self.flee().await,
        }
    }

    pub async fn flee(&mut self) -> Act<()> {
        self.say(format!(
            "running away, {:.0}% health and {} after it",
            self.client.view.share() * 100.0,
            self.client.view.attackers().len()
        ));
        self.fear();
        let Some(safety) = self.client.view.refuge(AUCTIONEER) else {
            return self.heal().await;
        };
        if !self.go(safety, 4.0).await? {
            self.approach(safety).await?;
        }
        self.heal().await
    }

    /// Wait until most of the health is back.
    pub async fn heal(&mut self) -> Act<()> {
        let end = Instant::now() + Duration::from_secs(120);
        while Instant::now() < end {
            if let Some(attacker) = self.client.view.attackers().first().copied() {
                // It followed, so there is nowhere left to run.
                if self.fight(attacker, false).await? == Fight::Pointless {
                    self.hesitate(2.0).await?;
                }
                continue;
            }
            if self.client.view.share() >= WELL {
                break;
            }
            self.client.pause(Duration::from_secs(1)).await?;
        }
        self.hesitate(1.5).await
    }

    /// Wait to come back to life, then avoid the place for a while.
    async fn recover(&mut self) -> Act<()> {
        if !self.client.view.dead() {
            return Ok(());
        }
        self.say("was killed");
        let luck = self.luck.entry(self.client.view.region).or_insert(1.0);
        *luck = (*luck * 0.5).max(0.05);
        // The load is gone. What it buys next is for itself.
        self.cargo = Load::default();
        self.fear();
        if !self.client.revive().await? {
            return Err(Stop::Lost(anyhow::anyhow!("did not come back to life")));
        }
        self.say(format!("is back with {} gold", self.client.view.bag.gold));
        self.plan_load();
        self.way.clear();
        self.hesitate(4.0).await
    }

    pub fn at_home(&self) -> bool {
        self.client.view.region == self.settings.home
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::trade::TRADES;
    use crate::wire::Item;

    fn bag(gold: i64, items: &[(&str, &str, i32)]) -> Bag {
        let mut bag = Bag {
            gold,
            ..Bag::default()
        };
        for (slot, key, count) in items {
            let item = Item {
                uid: 1,
                key: (*key).to_string(),
                tier: 1,
                count: *count,
            };
            bag.slots.insert((*slot).to_string(), item);
        }
        bag
    }

    #[test]
    fn walks_the_shortest_road_or_around_trouble() {
        let roads: Vec<Road> = [(1, 7), (7, 6), (1, 2), (2, 6), (6, 8)]
            .iter()
            .flat_map(|(a, b)| [(*a, *b), (*b, *a)])
            .map(|(from, to)| Road {
                from,
                to,
                spot: Spot::default(),
            })
            .collect();
        let avoid = |bad: u8| move |map: u8| if map == bad { 2.2 } else { 1.0 };
        assert_eq!(route(&roads, 1, 6, avoid(7)), [2, 6]);
        assert_eq!(route(&roads, 1, 6, avoid(2)), [7, 6]);
        assert_eq!(route(&roads, 8, 7, avoid(0)), [6, 7]);
        assert!(route(&roads, 1, 9, avoid(0)).is_empty());
    }

    /// Somebody sells every tool, weapon and coat for a little.
    fn shop() -> BTreeMap<i64, Order> {
        [
            ("woodcutting_axe", 80),
            ("pickaxe", 80),
            ("mace", 90),
            ("cloth_robe", 45),
        ]
        .iter()
        .zip(1..)
        .map(|((key, price), id)| {
            let order = Order {
                id,
                key: (*key).to_string(),
                tier: 1,
                count: 1,
                price: *price,
                sell: true,
                mine: false,
            };
            (id, order)
        })
        .collect()
    }

    fn at(home: bool, offered: bool) -> Moment {
        Moment {
            load: 20,
            home,
            offered,
            patient: false,
        }
    }

    #[test]
    fn works_through_the_whole_cycle() {
        let gathers = |trade: &&Trade| !trade.goods.is_empty();
        for trade in TRADES.iter().filter(gathers) {
            let outfit = Outfit::new(trade, 0);
            let shop = shop();
            let next = |bag: &Bag, home: bool| {
                next_task(bag, &shop, trade, &outfit, &|_, _| 0.0, at(home, false))
            };
            let main = trade.tool.unwrap_or("mace");
            // Without its tool it buys one at home, orders it, or earns gold.
            assert!(matches!(next(&bag(100, &[]), false), Task::Buy(_)));
            let empty = |gold| {
                next_task(
                    &bag(gold, &[]),
                    &BTreeMap::new(),
                    trade,
                    &outfit,
                    &|_, _| 0.0,
                    at(true, false),
                )
            };
            if let Some(tool) = trade.tool {
                assert_eq!(empty(300), Task::Forge(tool));
                assert_eq!(empty(5), Task::Broke);
            } else {
                // Bare hands are enough for some monsters.
                assert_eq!(empty(300), Task::Work);
                assert_eq!(empty(5), Task::Work);
            }
            assert!(matches!(
                next(&bag(90, &[("0", main, 1)]), true),
                Task::Wear(..)
            ));
            // Without armour it goes home for some first.
            let kit = [("main_hand", main, 1)];
            assert!(matches!(next(&bag(300, &kit), false), Task::Buy(_)));
            assert_eq!(next(&bag(100, &kit), false), Task::Work);
            let kit = [("main_hand", main, 1), ("chest", "cloth_robe", 1)];
            let with = |more: &[(&'static str, &'static str, i32)]| {
                let mut items = kit.to_vec();
                items.extend(more);
                bag(90, &items)
            };
            assert_eq!(next(&with(&[]), true), Task::Work);
            assert_eq!(next(&with(&[("0", trade.raw, 19)]), true), Task::Work);
            assert_eq!(next(&with(&[("0", trade.raw, 20)]), false), Task::Refine);
            let half = with(&[("0", trade.raw, 3), ("1", trade.goods[0], 8)]);
            assert_eq!(next(&half, true), Task::Refine);
            assert_eq!(next(&with(&[("1", trade.goods[4], 2)]), true), Task::Sell);
        }
    }

    #[test]
    fn goes_back_to_work_with_what_the_auction_house_had_no_room_for() {
        let trade = &TRADES[0];
        let outfit = Outfit::new(trade, 0);
        let next = |raw: i32, offered: bool| {
            let mut items = vec![
                ("main_hand", "woodcutting_axe", 1),
                ("chest", "robe", 1),
                ("0", trade.goods[0], 40),
            ];
            if raw > 0 {
                items.push(("1", trade.raw, raw));
            }
            let bag = bag(15, &items);
            next_task(
                &bag,
                &shop(),
                trade,
                &outfit,
                &|_, _| 0.0,
                at(false, offered),
            )
        };
        assert_eq!(next(0, false), Task::Sell);
        assert_eq!(next(0, true), Task::Work);
        assert_eq!(next(3, true), Task::Work);
        assert_eq!(next(20, true), Task::Refine);
    }

    #[test]
    fn without_gold_it_uses_up_its_logs_then_waits() {
        let trade = &TRADES[0];
        let outfit = Outfit::new(trade, 0);
        let sword = ("main_hand", "arming_sword", 1);
        let next =
            |bag: &Bag| next_task(bag, &shop(), trade, &outfit, &|_, _| 0.0, at(true, false));
        assert_eq!(next(&bag(9, &[sword])), Task::Broke);
        assert_eq!(next(&bag(9, &[sword, ("0", trade.raw, 2)])), Task::Refine);
    }
}
