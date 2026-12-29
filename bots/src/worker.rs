//! A bot that lives off one trade: bring something home, refine it, sell it.

use std::collections::BTreeMap;
use std::time::Duration;

use rand::rngs::StdRng;
use rand::{Rng, SeedableRng};
use tokio::time::Instant;

use crate::Activity;
use crate::chat::Voice;
use crate::client::{Act, Client, Stop};
use crate::crafter::Workshop;
use crate::gear::{Offer, Outfit};
use crate::hunter::Fight;
use crate::market::{self, Prices, STACK};
use crate::persona::Persona;
use crate::trade::{Source, Trade};
use crate::wire::{Bag, Point, Spot};

/// Service ids in town.
pub const AUCTIONEER: i32 = 104;
const BLACKSMITH: i32 = 107;

/// Bag request numbers, as in `scripts/wire.gd`.
const PICKUP_NEARBY: u8 = 1;
const BUY: u8 = 7;
const DROP: u8 = 11;
const EQUIP: u8 = 14;
pub const AUCTION_EDIT: u8 = 17;
pub const AUCTION_CREATE: u8 = 18;

/// Monsters with more health than this are bosses.
pub const BOSS_HEALTH: i32 = 600;
/// Unsold goods in the bag that make the bot stop working for a while.
const GLUT: i32 = 60;
/// Services and gates work within 2.45 metres.
const ARM: f64 = 2.3;
/// How long a place where the bot died stays off its list.
const FEAR: Duration = Duration::from_secs(600);

/// The first town, where the gates of all maps meet.
const CROSSROADS: u8 = 1;

/// Every other gate only leads to the first town.
fn next_stop(here: u8, goal: u8) -> u8 {
    if here == CROSSROADS { goal } else { CROSSROADS }
}

/// What people call a service, for the dashboard.
fn service_name(service: i32) -> &'static str {
    match service {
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
    Buy(Offer),
    Wear(Offer),
    Work,
    Refine,
    Sell,
    /// Nothing to work with and no gold for it.
    Broke,
}

/// `home` tells whether the shops are on this map. `offered` tells that the
/// goods in the bag are what the auction house had no room for.
fn next_task(
    bag: &Bag,
    trade: &Trade,
    outfit: &Outfit,
    load: i32,
    home: bool,
    offered: bool,
) -> Task {
    let raw = bag.count(trade.raw);
    let goods: i32 = if offered {
        0
    } else {
        trade.goods.iter().map(|key| bag.count(key)).sum()
    };
    if raw >= load || (raw > 0 && goods > 0) {
        return Task::Refine;
    }
    if goods > 0 {
        return Task::Sell;
    }
    if let Some(piece) = outfit.to_wear(bag) {
        return Task::Wear(piece);
    }
    if let Some(piece) = outfit.need(bag) {
        return Task::Buy(piece);
    }
    if !outfit.ready(bag) {
        return match trade.source {
            _ if raw > 0 => Task::Refine,
            // Bare fists will do for a monster.
            Source::Monsters => Task::Work,
            _ => Task::Broke,
        };
    }
    match outfit.upgrade(bag) {
        Some(piece) if raw == 0 && (home || outfit.exposed(bag)) => Task::Buy(piece),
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
    name: &'a str,
    pub persona: &'a Persona,
    pub client: Client,
    pub random: StdRng,
    pub trade: &'static Trade,
    outfit: Outfit,
    /// What to bring home this trip.
    pub load: i32,
    settings: Settings,
    activity: Activity,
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
    pub workshop: Workshop,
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
            prices: Prices::default(),
            offered: false,
            feared: Vec::new(),
            skipped: BTreeMap::new(),
            respect: BTreeMap::new(),
            workshop: Workshop::default(),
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
        let home = view.region == self.settings.home;
        // What it made is for sale, not for itself to wear.
        if home && self.merchandise().is_some() {
            return self.craft().await;
        }
        let task = next_task(
            &view.bag,
            self.trade,
            &self.outfit,
            self.load,
            home,
            self.offered,
        );
        let place = match task {
            Task::Buy(_) | Task::Refine | Task::Sell => self.settings.home,
            Task::Work => self.settings.map,
            Task::Wear(_) | Task::Broke => view.region,
        };
        if view.region != place {
            return self.travel(place).await;
        }
        if task == Task::Work && self.client.view.share() < self.persona.caution + 0.3 {
            self.say("catching breath");
            return self.heal().await;
        }
        match task {
            Task::Buy(piece) => self.buy(piece).await,
            Task::Wear(piece) => self.wear(piece).await,
            Task::Work => match self.trade.source {
                Source::Nodes(kind) => self.gather(kind).await,
                Source::Monsters => self.hunt().await,
                Source::Bench => self.craft().await,
            },
            Task::Refine => self.refine().await,
            Task::Sell => self.sell().await,
            Task::Broke => {
                self.say("out of gold, waiting for a sale");
                self.rest(60.0).await
            }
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

    /// Take the gate to another map, or to where that gate can be taken.
    async fn travel(&mut self, region: u8) -> Act<()> {
        let region = next_stop(self.client.view.region, region);
        let name = crate::REGIONS[usize::from(region) - 1];
        self.say(format!("travelling to {name}"));
        let gate = self.client.view.gate;
        if !self.stand_at(gate).await? {
            self.say("could not reach the travel gate");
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
            if !self.approach(spot.stand).await? {
                return Ok(false);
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

    async fn buy(&mut self, piece: Offer) -> Act<()> {
        if !self.visit(BLACKSMITH).await? {
            return Ok(());
        }
        let bought = self
            .client
            .bag(BUY, |body| {
                body.i32(BLACKSMITH)
                    .text("starter_blacksmith")
                    .text(piece.name)
                    .text("")
            })
            .await?;
        let name = piece.key.replace('_', " ");
        match bought {
            Ok(()) => {
                let gold = self.client.view.bag.gold;
                self.say(format!("bought {name}, {gold} gold left"));
                self.hesitate(1.0).await
            }
            Err(message) => {
                self.say(format!("could not buy {name}: {message}"));
                self.rest(15.0).await
            }
        }
    }

    async fn wear(&mut self, piece: Offer) -> Act<()> {
        let found = self
            .client
            .view
            .bag
            .carried()
            .find(|(_, item)| item.key == piece.key)
            .map(|(slot, item)| (slot.clone(), item.uid));
        let Some((slot, uid)) = found else {
            return Ok(());
        };
        let worn = self
            .client
            .bag(EQUIP, |body| body.text(&slot).text(piece.slot).i64(uid))
            .await?;
        if let Err(message) = worn {
            self.say(format!("could not wear {}: {message}", piece.key));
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

    /// Pick up what fell on the ground.
    pub async fn collect(&mut self) -> Act<()> {
        let raw = self.trade.raw;
        let on_ground = |bag: &Bag| {
            bag.drops
                .values()
                .find(|drop| drop.item.as_ref().is_some_and(|item| item.key == raw))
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
            if let Err(message) = self.client.bag(PICKUP_NEARBY, |body| body).await? {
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
            .find(|order| order.mine && order.sell && order.key == key)
            .cloned();
        let listed = order.as_ref().map_or(0, |order| order.count);
        let carried = view
            .bag
            .carried()
            .find(|(_, item)| item.key == key)
            .map(|(slot, item)| (slot.clone(), item.clone()));
        if order.is_none() && carried.is_none() {
            return Ok(());
        }
        let ask = self.prices.ask(key, tier, listed, self.persona.greed);
        let price = market::against(ask, key, tier, self.client.view.book.values());
        let result = match (order, carried) {
            (Some(order), _) => {
                let count = (listed + self.client.view.bag.count(key)).min(STACK);
                if count == listed && price == order.price {
                    self.prices.listed(key, listed);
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
                self.prices.listed(key, count);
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
            // No monster is after it, so a player or an old wound is.
            return self.flee().await;
        };
        match self.fight(first, true).await? {
            Fight::Won => self.after_fight().await,
            Fight::Losing | Fight::Pointless => self.flee().await,
        }
    }

    pub async fn flee(&mut self) -> Act<()> {
        self.say("running away");
        self.fear();
        let view = &self.client.view;
        let safety = view
            .services
            .get(&AUCTIONEER)
            .copied()
            .unwrap_or(view.gate)
            .stand;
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
            if self.client.view.share() >= 0.85 {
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
        self.fear();
        if !self.client.revive().await? {
            return Err(Stop::Lost(anyhow::anyhow!("did not come back to life")));
        }
        self.say(format!("is back with {} gold", self.client.view.bag.gold));
        self.plan_load();
        self.hesitate(4.0).await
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
                crafted: false,
            };
            bag.slots.insert((*slot).to_string(), item);
        }
        bag
    }

    #[test]
    fn gates_meet_in_the_first_town() {
        assert_eq!(crate::REGIONS[usize::from(CROSSROADS) - 1], "town");
        assert_eq!(next_stop(5, 7), CROSSROADS);
        assert_eq!(next_stop(5, CROSSROADS), CROSSROADS);
        assert_eq!(next_stop(CROSSROADS, 7), 7);
    }

    #[test]
    fn works_through_the_whole_cycle() {
        for trade in TRADES.iter().filter(|trade| trade.source != Source::Bench) {
            let outfit = Outfit::new(trade, 0);
            let next = |bag: &Bag, home: bool| next_task(bag, trade, &outfit, 20, home, false);
            let sword = ("main_hand", "arming_sword", 1);
            // Shops at home, works elsewhere with what it has.
            let mut kit = vec![sword];
            if let Some(tool) = &trade.tool {
                assert!(matches!(next(&bag(100, &kit), false), Task::Buy(_)));
                assert!(matches!(
                    next(&bag(90, &[sword, ("0", tool.key, 1)]), true),
                    Task::Wear(_)
                ));
                kit = vec![("main_hand", tool.key, 1)];
            }
            // Without armour it goes home for some first.
            assert!(matches!(next(&bag(90, &kit), false), Task::Buy(_)));
            assert_eq!(next(&bag(15, &kit), false), Task::Work);
            let robbed = next(&bag(5, &[]), false);
            let fists = trade.source == Source::Monsters;
            assert_eq!(robbed, if fists { Task::Work } else { Task::Broke });
            let kit = [("main_hand", outfit.main_key(), 1), ("chest", "robe", 1)];
            let with = |more: &[(&'static str, &'static str, i32)]| {
                let mut items = kit.to_vec();
                items.extend(more);
                bag(90, &items)
            };
            assert!(matches!(next(&with(&[]), true), Task::Buy(_)));
            assert_eq!(next(&with(&[]), false), Task::Work);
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
                ("main_hand", outfit.main_key(), 1),
                ("chest", "robe", 1),
                ("0", trade.goods[0], 40),
            ];
            if raw > 0 {
                items.push(("1", trade.raw, raw));
            }
            next_task(&bag(15, &items), trade, &outfit, 20, false, offered)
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
        let next = |bag: &Bag| next_task(bag, trade, &outfit, 20, true, false);
        assert_eq!(next(&bag(9, &[sword])), Task::Broke);
        assert_eq!(next(&bag(9, &[sword, ("0", trade.raw, 2)])), Task::Refine);
    }
}
