//! One bot's connection and what it can currently see of the world.

use std::collections::BTreeMap;
use std::time::Duration;

use anyhow::{Context, Result, anyhow, bail};
use futures_util::{SinkExt, StreamExt};
use tokio::net::TcpStream;
use tokio::time::{Instant, timeout_at};
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::{MaybeTlsStream, WebSocketStream, connect_async};

use crate::chat::Chat;
use crate::wire::{self, Bag, Body, Node, Order, Point, Prey, Road, Spot, Status, reply, request};

/// Why a bot had to drop what it was doing.
#[derive(Debug)]
pub enum Stop {
    /// It was killed.
    Dead,
    /// Something hurt it.
    Hurt,
    /// The connection broke or the server sent something unreadable.
    Lost(anyhow::Error),
}

impl From<anyhow::Error> for Stop {
    fn from(error: anyhow::Error) -> Self {
        Self::Lost(error)
    }
}

pub type Act<T> = std::result::Result<T, Stop>;

/// Everything the server has told this client so far.
#[derive(Default)]
pub struct View {
    pub id: i64,
    /// Code of the map it is on.
    pub region: u8,
    /// The road portals of all maps.
    pub roads: Vec<Road>,
    /// What the Black Market said it pays, the last time it was asked.
    pub offers: BTreeMap<String, (i64, i32)>,
    pub position: Point,
    /// The way it came on this map, without loops.
    pub trail: Vec<Point>,
    pub moving: bool,
    /// Other heroes on the map.
    pub others: BTreeMap<i64, Point>,
    pub heroes: BTreeMap<i64, Status>,
    pub monsters: BTreeMap<i64, Status>,
    /// Kind and place of the monsters on the map.
    pub prey: BTreeMap<i64, Prey>,
    pub nodes: BTreeMap<i64, Node>,
    pub bag: Bag,
    /// Whether the bag has arrived. It may well be empty.
    pub packed: bool,
    pub book: BTreeMap<i64, Order>,
    /// Whether the auction house has sent its offers yet.
    pub informed: bool,
    pub services: BTreeMap<i32, Spot>,
    /// The last notice about a refused action.
    pub notice: String,
}

impl View {
    /// Whether the server has sent what a bot needs to start.
    fn complete(&self) -> bool {
        self.packed && self.heroes.contains_key(&self.id)
    }

    pub fn health(&self) -> Status {
        self.heroes.get(&self.id).copied().unwrap_or_default()
    }

    /// Health left, from 0 to 1.
    pub fn share(&self) -> f64 {
        self.health().share()
    }

    pub fn dead(&self) -> bool {
        self.heroes
            .get(&self.id)
            .is_some_and(|status| status.max > 0 && status.hp <= 0)
    }

    /// How a living monster is doing. The server says nothing about harmless
    /// ones until somebody hurts them.
    pub fn monster(&self, id: i64) -> Option<Status> {
        let unhurt = Status {
            hp: 1,
            max: 1,
            target: 0,
        };
        self.prey.get(&id)?;
        let status = self.monsters.get(&id).copied().unwrap_or(unhurt);
        (status.hp > 0).then_some(status)
    }

    /// The nearest place monsters and robbers cannot follow to.
    pub fn refuge(&self, auctioneer: i32) -> Option<Point> {
        self.roads
            .iter()
            .filter(|road| road.from == self.region)
            .map(|road| road.spot.stand)
            .chain(self.services.get(&auctioneer).map(|spot| spot.stand))
            .min_by(|a, b| {
                let far = |point: &Point| self.position.distance(*point);
                far(a).total_cmp(&far(b))
            })
    }

    /// Monsters coming for this bot.
    pub fn attackers(&self) -> Vec<i64> {
        self.monsters
            .iter()
            .filter(|(_, status)| status.target == self.id && status.hp > 0)
            .map(|(id, _)| *id)
            .collect()
    }
}

/// Metres between two marks on the trail.
const STRIDE: f64 = 12.0;

/// Remember a step of the way. Coming back to an old mark forgets the loop.
fn extend(trail: &mut Vec<Point>, here: Point) {
    match trail.iter().position(|mark| mark.distance(here) < STRIDE) {
        Some(index) => trail.truncate(index + 1),
        None => trail.push(here),
    }
}

pub struct Client {
    socket: WebSocketStream<MaybeTlsStream<TcpStream>>,
    sequence: u16,
    pub view: View,
    /// Pieces of a combat message too large for one frame.
    partial: Vec<u8>,
    /// Sequence and complaint of the last answered bag request.
    answered: Option<(u16, String)>,
    planned: Option<(u16, bool)>,
    character: Option<i32>,
    refused: Option<String>,
    entered: bool,
    hurt: bool,
    /// It was moved to another map and has not told the server that it is
    /// ready there. Until then the server ignores everything it does.
    moved: bool,
    pub chat: Chat,
    /// Whether an injury interrupts the current action.
    pub alert: bool,
}

impl Client {
    /// Connect, sign in with the bot key and enter the world.
    pub async fn join(server: &str, key: &str, name: &str, look: i32) -> Result<Self> {
        let (socket, _) = connect_async(server).await.context("connecting")?;
        let mut client = Self {
            socket,
            sequence: 0,
            view: View::default(),
            partial: Vec::new(),
            answered: None,
            planned: None,
            character: None,
            refused: None,
            entered: false,
            hurt: false,
            moved: false,
            chat: Chat::default(),
            alert: false,
        };
        let limit = Duration::from_secs(20);
        let hello = Body::default().i32(wire::BUILD).done();
        client.send(request::HELLO, &hello).await?;
        let body = Body::default().text(key).text(name).i32(look).done();
        client.send(request::BOT_LOGIN, &body).await?;
        client
            .settle(limit, |client| {
                client.character.is_some() || client.refused.is_some()
            })
            .await
            .context("the server refused the bot key")?;
        if let Some(message) = client.refused.take() {
            bail!("login refused: {message}");
        }
        let character = client.character.context("no character")?;
        client
            .send(request::ENTER_WORLD, &Body::default().i32(character).done())
            .await?;
        let ready = |client: &Self| client.entered && client.view.complete();
        if !client.settle(limit, ready).await? {
            bail!(
                "could not enter the world: position {}, bag {}, health {}",
                client.entered,
                client.view.packed,
                client.view.heroes.contains_key(&client.view.id)
            );
        }
        Ok(client)
    }

    async fn send(&mut self, kind: u16, payload: &[u8]) -> Result<u16> {
        self.sequence = self.sequence.wrapping_add(1);
        let bytes = wire::frame(kind, self.sequence, payload);
        self.socket.send(Message::Binary(bytes.into())).await?;
        Ok(self.sequence)
    }

    /// Read messages until `done` or the time is up. Returns whether `done`.
    async fn settle(&mut self, limit: Duration, done: impl Fn(&Self) -> bool) -> Result<bool> {
        let deadline = Instant::now() + limit;
        while !done(self) {
            let Ok(message) = timeout_at(deadline, self.socket.next()).await else {
                return Ok(false);
            };
            match message.ok_or_else(|| anyhow!("the server closed the connection"))?? {
                Message::Binary(bytes) => self.receive(&bytes)?,
                Message::Ping(_) => self.socket.flush().await?,
                Message::Close(_) => bail!("the server closed the connection"),
                _ => {}
            }
            // Also after a death: that brings a character home by itself.
            if std::mem::take(&mut self.moved) {
                let region = self.view.region;
                self.send(request::ZONE_READY, &[region]).await?;
            }
        }
        Ok(true)
    }

    fn receive(&mut self, bytes: &[u8]) -> Result<()> {
        let (kind, sequence, payload) = wire::unframe(bytes)?;
        match kind {
            reply::LOGIN => {
                let (accepted, message) = wire::login(payload)?;
                if !accepted {
                    self.refused = Some(message);
                }
            }
            reply::CHARACTERS => self.character = Some(wire::first_character(payload)?),
            reply::SNAPSHOT | reply::POSITIONS => {
                let positions = wire::positions(payload)?;
                self.entered = true;
                self.view.id = positions.own;
                self.view.others.clear();
                for walker in positions.walkers {
                    if walker.id == positions.own {
                        self.view.position = walker.point;
                        extend(&mut self.view.trail, walker.point);
                        self.view.moving = walker.moving;
                    } else {
                        self.view.others.insert(walker.id, walker.point);
                    }
                }
            }
            reply::MONSTERS => self.view.prey = wire::monsters(payload)?,
            reply::MOVE_PLAN => self.planned = Some((sequence, wire::move_plan(payload)?)),
            reply::INVENTORY => {
                let (bag, message) = wire::inventory(payload)?;
                self.view.bag = bag;
                self.view.packed = true;
                self.answered = Some((sequence, message));
            }
            reply::AUCTION => {
                let update = wire::auction(payload)?;
                if update.reset {
                    self.view.informed = true;
                    self.view.book.clear();
                }
                for order in update.orders {
                    if order.count == 0 {
                        self.view.book.remove(&order.id);
                    } else {
                        self.view.book.insert(order.id, order);
                    }
                }
            }
            reply::NPCS => self.view.services = wire::npcs(payload)?,
            reply::TELEPORTS => self.view.roads = wire::roads(payload)?,
            reply::MARKET_OFFERS => self.view.offers = wire::offers(payload)?,
            reply::COMBAT_PART => self.partial.extend_from_slice(payload),
            reply::COMBAT => {
                let mut whole = std::mem::take(&mut self.partial);
                whole.extend_from_slice(payload);
                let combat = wire::combat(&whole)?;
                let before = self.view.health().hp;
                self.view.heroes = combat.heroes;
                self.view.monsters = combat.monsters;
                if let Some(nodes) = combat.nodes {
                    self.view.nodes = nodes.into_iter().map(|node| (node.id, node)).collect();
                }
                if !combat.message.is_empty() {
                    self.view.notice = combat.message;
                }
                self.hurt |= self.view.health().hp < before;
            }
            reply::CHAT => {
                if let Some((id, sender)) = wire::whisper(payload)?
                    && id != self.view.id
                {
                    self.chat.hear(&sender);
                }
            }
            reply::ZONE => match wire::zone(payload)? {
                Ok((region, _)) => {
                    if region != self.view.region {
                        // The first map comes with entering the world.
                        self.moved = self.view.region != 0;
                        // Nothing seen on the old map holds here.
                        self.view.others.clear();
                        self.view.heroes.clear();
                        self.view.monsters.clear();
                        self.view.prey.clear();
                        self.view.trail.clear();
                        self.view.nodes.clear();
                        self.view.services.clear();
                    }
                    self.view.region = region;
                }
                Err(message) => self.view.notice = message,
            },
            _ => {}
        }
        Ok(())
    }

    /// Wait until `done` or the time is up. Death always interrupts; an injury
    /// does while the bot is alert.
    pub async fn until(&mut self, limit: Duration, done: impl Fn(&View) -> bool) -> Act<bool> {
        let end = Instant::now() + limit;
        let done = loop {
            while let Some(line) = self.chat.ready() {
                self.send(request::CHAT, &Body::default().text(&line).done())
                    .await?;
            }
            // Wake up to answer a whisper, then go on waiting.
            let wake = self.chat.next().map_or(end, |at| at.min(end));
            let done = self
                .settle(wake - Instant::now(), |client| {
                    client.view.dead()
                        || (client.alert && client.hurt)
                        || client.chat.next().is_some_and(|at| at < wake)
                        || done(&client.view)
                })
                .await?;
            let stopped = self.view.dead() || (self.alert && self.hurt);
            if stopped
                || Instant::now() >= end
                || (done && self.chat.next().is_none_or(|at| at >= wake))
            {
                break done;
            }
        };
        if self.view.dead() {
            return Err(Stop::Dead);
        }
        if self.alert && std::mem::take(&mut self.hurt) {
            return Err(Stop::Hurt);
        }
        Ok(done)
    }

    pub async fn pause(&mut self, time: Duration) -> Act<()> {
        self.until(time, |_| false).await.map(|_| ())
    }

    /// Wait for the server to bring a killed character back.
    pub async fn revive(&mut self) -> Result<bool> {
        let alive = self
            .settle(Duration::from_secs(30), |client| {
                // On the way home it knows nothing about itself.
                client.view.heroes.contains_key(&client.view.id) && !client.view.dead()
            })
            .await?;
        self.hurt = false;
        Ok(alive)
    }

    /// Start watching for injuries again, forgetting old ones.
    pub fn calm(&mut self) {
        self.hurt = false;
        self.alert = true;
    }

    /// Click the ground. Returns whether the server found a way.
    pub async fn click(&mut self, target: Point) -> Act<bool> {
        let sequence = self
            .send(request::MOVE_TO, &Body::default().point(target).done())
            .await?;
        self.settle(Duration::from_secs(5), |client| {
            client.view.dead() || client.planned.is_some_and(|(seen, _)| seen == sequence)
        })
        .await?;
        if self.view.dead() {
            return Err(Stop::Dead);
        }
        Ok(self.planned == Some((sequence, true)))
    }

    /// Use the road portal the bot stands at. The inner error is the server's reason
    /// for refusing.
    pub async fn travel(&mut self, region: u8) -> Act<std::result::Result<(), String>> {
        let origin = self.view.region;
        self.view.notice.clear();
        self.send(request::TELEPORT, &[origin, region]).await?;
        self.settle(Duration::from_secs(10), |client| {
            client.view.region == region || !client.view.notice.is_empty()
        })
        .await?;
        if self.view.region != region {
            if self.view.dead() {
                return Err(Stop::Dead);
            }
            return Ok(Err(std::mem::take(&mut self.view.notice)));
        }
        let seen = |client: &Self| client.view.heroes.contains_key(&client.view.id);
        if !self.settle(Duration::from_secs(20), seen).await? {
            return Err(anyhow!("the new map did not load").into());
        }
        Ok(Ok(()))
    }

    pub async fn gather(&mut self, node: i64) -> Act<()> {
        self.view.notice.clear();
        let body = Body::default().i32(node as i32).done();
        self.send(request::GATHER, &body).await?;
        Ok(())
    }

    pub async fn attack(&mut self, target: i64) -> Act<()> {
        let body = Body::default().i32(target as i32).done();
        self.send(request::ATTACK, &body).await?;
        Ok(())
    }

    /// Use the skill of a worn item on the target: 1 weapon, 2 shield,
    /// 3 helmet, 4 chest, 5 legs, 6 boots.
    pub async fn skill(&mut self, slot: u8, target: i64) -> Act<()> {
        let view = &self.view;
        let place = view.prey.get(&target).map_or(view.position, |it| it.point);
        let (x, z) = (place.x - view.position.x, place.z - view.position.z);
        let length = f64::from(x).hypot(f64::from(z)).max(1.0);
        let part = |value: i32| (f64::from(value) / length * 1000.0) as i16;
        let body = Body::default().u8(slot).i16(part(x)).i16(part(z)).done();
        self.send(request::SKILL, &body).await?;
        Ok(())
    }

    /// Send a bag request. The inner error is the server's reason for refusing.
    pub async fn bag(
        &mut self,
        action: u8,
        fields: impl Fn(Body) -> Body,
    ) -> Act<std::result::Result<(), String>> {
        for _ in 0..3 {
            let body = Body::default().u8(action).i64(self.view.bag.rev);
            self.answered = None;
            let sequence = self.send(request::INVENTORY, &fields(body).done()).await?;
            let answered = self
                .settle(Duration::from_secs(10), |client| {
                    client
                        .answered
                        .as_ref()
                        .is_some_and(|(seen, _)| *seen == sequence)
                })
                .await?;
            if self.view.dead() {
                return Err(Stop::Dead);
            }
            if !answered {
                return Ok(Err("No answer.".to_string()));
            }
            let message = self
                .answered
                .take()
                .map_or_else(String::new, |(_, message)| message);
            if message.is_empty() {
                return Ok(Ok(()));
            }
            // A sale or a pickup changed the bag at the same moment.
            if message != "Bag changed. Try again." {
                return Ok(Err(message));
            }
        }
        Ok(Err("The bag keeps changing.".to_string()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_bot_with_an_empty_bag_can_start() {
        let mut view = View {
            id: 7,
            ..View::default()
        };
        view.heroes.insert(7, Status::default());
        assert!(!view.complete());
        view.packed = true;
        assert!(view.bag.slots.is_empty() && view.complete());
        view.heroes.clear();
        assert!(!view.complete());
    }

    #[test]
    fn harmless_monsters_count_as_unhurt() {
        let mut view = View::default();
        let bee = |x: i32| Prey {
            species: "bee".to_string(),
            point: Point { x, y: 0, z: 0 },
        };
        view.prey.insert(1, bee(0));
        view.prey.insert(2, bee(5000));
        let dead = Status {
            hp: 0,
            max: 30,
            target: 0,
        };
        view.monsters.insert(2, dead);
        assert_eq!(view.monster(1).map(Status::share), Some(1.0));
        assert_eq!(view.monster(2), None);
        assert_eq!(view.monster(3), None);
    }

    #[test]
    fn the_trail_leads_back_without_loops() {
        let at = |x: i32, z: i32| Point {
            x: x * 1000,
            y: 0,
            z: z * 1000,
        };
        let mut trail = Vec::new();
        for x in 0..=40 {
            extend(&mut trail, at(x, 0));
        }
        assert_eq!(trail, [at(0, 0), at(12, 0), at(24, 0), at(36, 0)]);
        // Around a corner and back to the second mark.
        for step in [at(36, 14), at(24, 14), at(12, 11)] {
            extend(&mut trail, step);
        }
        assert_eq!(trail, [at(0, 0), at(12, 0)]);
    }
}
