//! The game's network format, as an ordinary client sees it. The layouts match
//! `scripts/wire.gd`; nothing here comes from the server's code.

use std::collections::BTreeMap;

use anyhow::{Context, Result, ensure};

const HEADER: usize = 8;

/// Requests a bot can send.
pub mod request {
    pub const ENTER_WORLD: u16 = 0x0002;
    pub const BOT_LOGIN: u16 = 0x000A;
    pub const HELLO: u16 = 0x000B;
    pub const MOVE_TO: u16 = 0x0101;
    pub const INVENTORY: u16 = 0x020F;
    pub const ATTACK: u16 = 0x0401;
    pub const CHAT: u16 = 0x0601;
    pub const SKILL: u16 = 0x0405;
    pub const GATHER: u16 = 0x0403;
    pub const TELEPORT: u16 = 0x0305;
    pub const ZONE_READY: u16 = 0x0308;
}

/// Messages a bot understands. Everything else is skipped.
pub mod reply {
    pub const LOGIN: u16 = 0x8001;
    pub const CHARACTERS: u16 = 0x8002;
    pub const SNAPSHOT: u16 = 0x8101;
    pub const MOVE_PLAN: u16 = 0x8105;
    pub const POSITIONS: u16 = 0x8107;
    pub const MONSTERS: u16 = 0x8108;
    pub const INVENTORY: u16 = 0x8201;
    pub const AUCTION: u16 = 0x820F;
    pub const MARKET_OFFERS: u16 = 0x8217;
    pub const NPCS: u16 = 0x8303;
    pub const TELEPORTS: u16 = 0x8304;
    pub const COMBAT: u16 = 0x8401;
    pub const COMBAT_PART: u16 = 0x840F;
    pub const ZONE: u16 = 0x8501;
    pub const CHAT: u16 = 0x8601;
}

/// The client version whose messages this program reads. The server sends the
/// teleports and the Black Market's offers only to clients that name theirs.
pub const BUILD: i32 = 19;

/// Ground position in millimetres. `z` is the second ground axis, `y` is up.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Point {
    pub x: i32,
    pub y: i32,
    pub z: i32,
}

impl Point {
    /// Distance along the ground in metres.
    pub fn distance(self, other: Self) -> f64 {
        let x = f64::from(self.x) - f64::from(other.x);
        let z = f64::from(self.z) - f64::from(other.z);
        x.hypot(z) / 1000.0
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Item {
    pub uid: i64,
    pub key: String,
    pub tier: i32,
    pub count: i32,
}

impl Item {
    /// The bench's name for this piece.
    pub fn name(&self) -> String {
        format!("{}_t{}", self.key, self.tier)
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Drop {
    pub item: Option<Item>,
    pub point: Point,
}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct Bag {
    pub rev: i64,
    pub gold: i64,
    pub slots: BTreeMap<String, Item>,
    /// Loot on the ground that belongs to this character.
    pub drops: BTreeMap<i64, Drop>,
}

impl Bag {
    /// Bag slots are numbered; worn gear uses named slots.
    pub fn carried(&self) -> impl Iterator<Item = (&String, &Item)> {
        self.slots
            .iter()
            .filter(|(slot, _)| slot.bytes().all(|byte| byte.is_ascii_digit()))
    }

    /// How many it carries, without what it wears.
    pub fn count(&self, key: &str) -> i32 {
        self.carried()
            .filter(|(_, item)| item.key == key)
            .map(|(_, item)| item.count)
            .sum()
    }

    pub fn count_tier(&self, key: &str, tier: i32) -> i32 {
        self.carried()
            .filter(|(_, item)| item.key == key && item.tier == tier)
            .map(|(_, item)| item.count)
            .sum()
    }

    /// The special ingredients it carries, each kind and tier once.
    pub fn specials(&self) -> Vec<(String, i32)> {
        let mut found: Vec<_> = self
            .carried()
            .filter(|(_, item)| crate::trade::is_special(&item.key))
            .map(|(_, item)| (item.key.clone(), item.tier))
            .collect();
        found.sort_unstable();
        found.dedup();
        found
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Order {
    pub id: i64,
    pub key: String,
    pub tier: i32,
    pub count: i32,
    pub price: i64,
    pub sell: bool,
    pub mine: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct AuctionUpdate {
    pub reset: bool,
    pub orders: Vec<Order>,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Node {
    pub id: i64,
    pub kind: String,
    pub worker: i64,
    pub point: Point,
}

#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Status {
    pub hp: i32,
    pub max: i32,
    pub target: i64,
}

impl Status {
    /// Health left, from 0 to 1.
    pub fn share(self) -> f64 {
        f64::from(self.hp) / f64::from(self.max.max(1))
    }
}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct Combat {
    /// `None` when the nodes did not change.
    pub nodes: Option<Vec<Node>>,
    pub heroes: BTreeMap<i64, Status>,
    pub monsters: BTreeMap<i64, Status>,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Walker {
    pub id: i64,
    pub point: Point,
    pub moving: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Positions {
    pub own: i64,
    pub walkers: Vec<Walker>,
}

fn checksum(payload: &[u8], kind: u16, sequence: u16) -> u16 {
    payload.iter().fold(0, |sum, byte| sum ^ u16::from(*byte)) ^ (kind & 0xFF) ^ (sequence & 0xFF)
}

/// Wrap a payload in the message header.
pub fn frame(kind: u16, sequence: u16, payload: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(HEADER + payload.len());
    out.extend(((HEADER + payload.len()) as u16).to_be_bytes());
    out.extend(sequence.to_be_bytes());
    out.extend(kind.to_be_bytes());
    out.extend(checksum(payload, kind, sequence).to_be_bytes());
    out.extend(payload);
    out
}

/// Split a message into its kind, sequence and payload.
pub fn unframe(bytes: &[u8]) -> Result<(u16, u16, &[u8])> {
    ensure!(bytes.len() >= HEADER, "message is too short");
    let word = |at: usize| u16::from_be_bytes([bytes[at], bytes[at + 1]]);
    ensure!(usize::from(word(0)) == bytes.len(), "wrong message length");
    let (sequence, kind) = (word(2), word(4));
    let payload = &bytes[HEADER..];
    ensure!(
        word(6) == checksum(payload, kind, sequence),
        "wrong checksum"
    );
    Ok((kind, sequence, payload))
}

/// Builds a request payload.
#[derive(Default)]
pub struct Body(Vec<u8>);

impl Body {
    pub fn u8(mut self, value: u8) -> Self {
        self.0.push(value);
        self
    }

    pub fn i16(mut self, value: i16) -> Self {
        self.0.extend(value.to_be_bytes());
        self
    }

    pub fn i32(mut self, value: i32) -> Self {
        self.0.extend(value.to_be_bytes());
        self
    }

    pub fn i64(mut self, value: i64) -> Self {
        self.0.extend(value.to_be_bytes());
        self
    }

    pub fn text(mut self, value: &str) -> Self {
        self.0.extend((value.len() as u16).to_be_bytes());
        self.0.extend(value.as_bytes());
        self
    }

    pub fn point(self, value: Point) -> Self {
        // Move requests put the height last.
        self.i32(value.x).i32(value.z).i32(value.y)
    }

    pub fn done(self) -> Vec<u8> {
        self.0
    }
}

struct Reader<'a>(&'a [u8]);

impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N]> {
        let (head, rest) = self
            .0
            .split_first_chunk::<N>()
            .context("message ended early")?;
        self.0 = rest;
        Ok(*head)
    }

    fn u8(&mut self) -> Result<u8> {
        Ok(u8::from_be_bytes(self.take()?))
    }

    fn u16(&mut self) -> Result<u16> {
        Ok(u16::from_be_bytes(self.take()?))
    }

    fn i32(&mut self) -> Result<i32> {
        Ok(i32::from_be_bytes(self.take()?))
    }

    fn i64(&mut self) -> Result<i64> {
        Ok(i64::from_be_bytes(self.take()?))
    }

    fn skip(&mut self, bytes: usize) -> Result<()> {
        self.0 = self.0.get(bytes..).context("message ended early")?;
        Ok(())
    }

    fn text(&mut self) -> Result<String> {
        let length = usize::from(self.u16()?);
        let bytes = self.0.get(..length).context("message ended early")?;
        let text = std::str::from_utf8(bytes)?.to_string();
        self.0 = &self.0[length..];
        Ok(text)
    }

    fn point(&mut self) -> Result<Point> {
        Ok(Point {
            x: self.i32()?,
            y: self.i32()?,
            z: self.i32()?,
        })
    }

    fn item(&mut self) -> Result<Item> {
        let item = Item {
            uid: self.i64()?,
            key: self.text()?,
            tier: self.i32()?,
            count: self.i32()?,
        };
        self.i32()?;
        let flags = self.u8()?;
        for flag in [1, 2] {
            if flags & flag != 0 {
                self.text()?;
            }
        }
        Ok(item)
    }

    fn items(&mut self) -> Result<BTreeMap<String, Item>> {
        (0..self.u16()?)
            .map(|_| Ok((self.text()?, self.item()?)))
            .collect()
    }

    fn statuses(&mut self) -> Result<BTreeMap<i64, Status>> {
        (0..self.u16()?)
            .map(|_| Ok((i64::from(self.i32()?), self.status()?)))
            .collect()
    }

    fn status(&mut self) -> Result<Status> {
        let status = Status {
            hp: self.i32()?,
            max: self.i32()?,
            target: self.i64()?,
        };
        let flags = self.u8()?;
        if flags & 1 != 0 {
            self.text()?;
        }
        for _ in 0..self.u16()? {
            self.text()?;
            self.skip(36)?;
        }
        if flags & 2 != 0 {
            self.i32()?;
            self.text()?;
            self.skip(24)?;
        }
        if flags & 4 != 0 {
            self.text()?;
            self.skip(32)?;
            if self.u8()? != 0 {
                self.skip(8)?;
            }
        }
        if flags & 8 != 0 {
            self.u8()?;
        }
        Ok(status)
    }
}

/// Whether the login worked, with the server's message.
pub fn login(payload: &[u8]) -> Result<(bool, String)> {
    let mut reader = Reader(payload);
    Ok((reader.u8()? == 1, reader.text()?))
}

/// Id of the first character on the account.
pub fn first_character(payload: &[u8]) -> Result<i32> {
    let mut reader = Reader(payload);
    reader.text()?;
    ensure!(reader.u8()? > 0, "the account has no character");
    reader.i32()
}

pub fn positions(payload: &[u8]) -> Result<Positions> {
    let mut reader = Reader(payload);
    reader.i64()?;
    let own = i64::from(reader.i32()?);
    reader.u8()?;
    let walkers = (0..reader.u16()?)
        .map(|_| {
            Ok(Walker {
                id: i64::from(reader.i32()?),
                point: reader.point()?,
                moving: reader.u8()? != 0,
            })
        })
        .collect::<Result<_>>()?;
    Ok(Positions { own, walkers })
}

/// Id and name of whoever sent this whisper. `None` for everything else.
pub fn whisper(payload: &[u8]) -> Result<Option<(i64, String)>> {
    let mut reader = Reader(payload);
    if reader.u8()? != 0 || reader.text()? != "whisper" {
        return Ok(None);
    }
    let sender = reader.text()?;
    Ok(Some((i64::from(reader.i32()?), sender)))
}

/// A monster on the map.
#[derive(Debug, Clone, PartialEq)]
pub struct Prey {
    pub species: String,
    pub point: Point,
}

pub fn monsters(payload: &[u8]) -> Result<BTreeMap<i64, Prey>> {
    let mut reader = Reader(payload);
    reader.i64()?;
    (0..reader.u16()?)
        .map(|_| {
            let id = i64::from(reader.i32()?);
            reader.i32()?;
            let point = reader.point()?;
            let species = reader.text()?;
            Ok((id, Prey { species, point }))
        })
        .collect()
}

pub fn move_plan(payload: &[u8]) -> Result<bool> {
    Ok(Reader(payload).u8()? != 0)
}

/// The region code and its travel gate, or why the server refused to travel.
pub fn zone(payload: &[u8]) -> Result<std::result::Result<(u8, Spot), String>> {
    let mut reader = Reader(payload);
    let region = reader.u8()?;
    if region == 0 {
        return Ok(Err(reader.text()?));
    }
    reader.point()?;
    let (site, stand) = (reader.point()?, reader.point()?);
    Ok(Ok((region, Spot { site, stand })))
}

/// Something a hero has to stand beside to use.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Spot {
    pub site: Point,
    /// Free ground next to it.
    pub stand: Point,
}

/// Every service in the region.
pub fn npcs(payload: &[u8]) -> Result<BTreeMap<i32, Spot>> {
    let mut reader = Reader(payload);
    reader.text()?;
    (0..reader.u16()?)
        .map(|_| {
            let id = reader.i32()?;
            reader.text()?;
            let site = reader.point()?;
            reader.skip(8)?;
            let stand = reader.point()?;
            Ok((id, Spot { site, stand }))
        })
        .collect()
}

/// The bag, and the server's complaint if it refused the request.
pub fn inventory(payload: &[u8]) -> Result<(Bag, String)> {
    let mut reader = Reader(payload);
    let receipt = reader.u8()? != 0;
    let mut bag = Bag {
        rev: reader.i64()?,
        ..Bag::default()
    };
    reader.i64()?;
    bag.gold = reader.i64()?;
    reader.skip(16)?;
    let flags = reader.u8()?;
    for flag in [1, 2, 4] {
        if flags & flag != 0 {
            let count = usize::from(reader.u16()?);
            reader.skip(count * 4)?;
        }
    }
    bag.slots = reader.items()?;
    reader.items()?;
    for _ in 0..reader.u16()? {
        let id = reader.i64()?;
        let item = if reader.u8()? != 0 {
            Some(reader.item()?)
        } else {
            None
        };
        reader.text()?;
        let point = reader.point()?;
        reader.skip(12 + 8 + 4)?;
        bag.drops.insert(id, Drop { item, point });
    }
    let message = if receipt {
        String::new()
    } else {
        reader.text()?
    };
    Ok((bag, message))
}

/// A road portal: one map's end of a road, and where the other end is.
#[derive(Debug, Clone, PartialEq)]
pub struct Road {
    /// Region codes.
    pub from: u8,
    pub to: u8,
    pub spot: Spot,
}

/// Every road portal of the world. Travel gates have no other end and are left
/// out: bots walk.
pub fn roads(payload: &[u8]) -> Result<Vec<Road>> {
    let mut reader = Reader(payload);
    let gates = (0..reader.u16()?)
        .map(|_| {
            let (id, region, partner) = (reader.text()?, reader.text()?, reader.text()?);
            let (site, arrival) = (reader.point()?, reader.point()?);
            // Players arrive too far away to go back at once.
            let part = 1.7 / site.distance(arrival).max(1.7);
            let stand = Point {
                x: site.x + (f64::from(arrival.x - site.x) * part) as i32,
                z: site.z + (f64::from(arrival.z - site.z) * part) as i32,
                ..arrival
            };
            Ok((id, region, partner, Spot { site, stand }))
        })
        .collect::<Result<Vec<_>>>()?;
    let code = |name: &str| crate::region_code(name);
    Ok(gates
        .iter()
        .filter_map(|(_, region, partner, spot)| {
            let (_, other, _, _) = gates.iter().find(|(id, ..)| id == partner)?;
            Some(Road {
                from: code(region)?,
                to: code(other)?,
                spot: *spot,
            })
        })
        .collect())
}

/// What the Black Market pays, by recipe name, and how many it still wants
/// today at that price.
pub fn offers(payload: &[u8]) -> Result<BTreeMap<String, (i64, i32)>> {
    let mut reader = Reader(payload);
    let rows = (0..reader.u16()?)
        .map(|_| {
            let (key, tier) = (reader.text()?, reader.i32()?);
            Ok((format!("{key}_t{tier}"), reader.i64()?))
        })
        .collect::<Result<Vec<_>>>()?;
    rows.into_iter()
        .map(|(name, price)| Ok((name, (price, reader.i32()?))))
        .collect()
}

pub fn auction(payload: &[u8]) -> Result<AuctionUpdate> {
    let mut reader = Reader(payload);
    let reset = reader.u8()? & 1 != 0;
    let orders = (0..reader.u16()?)
        .map(|_| {
            let mut order = Order {
                id: reader.i64()?,
                key: reader.text()?,
                tier: reader.i32()?,
                count: reader.i32()?,
                price: reader.i64()?,
                sell: false,
                mine: false,
            };
            let flags = reader.u8()?;
            order.sell = flags & 1 != 0;
            order.mine = flags & 2 != 0;
            if flags & 4 != 0 {
                reader.text()?;
            }
            Ok(order)
        })
        .collect::<Result<_>>()?;
    Ok(AuctionUpdate { reset, orders })
}

pub fn combat(payload: &[u8]) -> Result<Combat> {
    let mut reader = Reader(payload);
    reader.i64()?;
    let count = reader.u16()?;
    let nodes = if count == u16::MAX {
        None
    } else {
        Some(
            (0..count)
                .map(|_| {
                    let id = reader.i64()?;
                    let kind = reader.text()?;
                    reader.skip(8)?;
                    let worker = reader.i64()?;
                    reader.skip(16)?;
                    Ok(Node {
                        id,
                        kind,
                        worker,
                        point: reader.point()?,
                    })
                })
                .collect::<Result<_>>()?,
        )
    };
    let heroes = reader.statuses()?;
    let monsters = reader.statuses()?;
    for _ in 0..reader.u16()? {
        reader.text()?;
        reader.skip(8)?;
        reader.text()?;
        reader.skip(8)?;
    }
    for _ in 0..reader.u16()? {
        reader.text()?;
        reader.skip(8)?;
    }
    reader.skip(8)?;
    Ok(Combat {
        nodes,
        heroes,
        monsters,
        message: reader.text()?,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn zones_carry_the_gate_or_a_refusal() {
        let mut body = Body::default().u8(3);
        for value in 1..=9 {
            body = body.i32(value);
        }
        let gate = Spot {
            site: Point { x: 4, y: 5, z: 6 },
            stand: Point { x: 7, y: 8, z: 9 },
        };
        assert_eq!(zone(&body.done()).unwrap(), Ok((3, gate)));
        let refused = Body::default().u8(0).text("Defeated").done();
        assert_eq!(zone(&refused).unwrap(), Err("Defeated".to_string()));
    }

    #[test]
    fn roads_have_two_ends_and_gates_to_everywhere_are_ignored() {
        let mut body = Body::default().i16(3);
        for (id, region, partner) in [
            ("travel_town", "town", ""),
            ("town_N", "town", "pines_S"),
            ("pines_S", "pines", "town_N"),
        ] {
            body = body.text(id).text(region).text(partner);
            for value in [1000, 0, 4000, 1000, 5, 7400] {
                body = body.i32(value);
            }
        }
        let seen = roads(&body.done()).unwrap();
        let ends: Vec<_> = seen.iter().map(|road| (road.from, road.to)).collect();
        assert_eq!(ends, [(1, 7), (7, 1)]);
        let stand = Point {
            x: 1000,
            y: 5,
            z: 5700,
        };
        assert_eq!(seen[0].spot.stand, stand);
    }

    #[test]
    fn reads_what_the_black_market_pays() {
        let body = Body::default().i16(2);
        let body = body.text("katana").i32(3).i64(3200).text("cape").i32(1);
        let seen = offers(&body.i64(110).i32(9).i32(0).done()).unwrap();
        assert_eq!(seen["katana_t3"], (3200, 9));
        assert_eq!(seen["cape_t1"], (110, 0));
    }

    #[test]
    fn only_whispers_are_heard() {
        let line = |channel: &str| {
            let body = Body::default().u8(0).text(channel).text("Ana").i32(7);
            whisper(&body.text("Alder").text("hi").done()).unwrap()
        };
        assert_eq!(line("whisper"), Some((7, "Ana".to_string())));
        assert_eq!(line("world"), None);
        let notice = Body::default().u8(1).text("whisper").done();
        assert_eq!(whisper(&notice).unwrap(), None);
    }

    #[test]
    fn reads_monsters() {
        let body = Body::default().i64(4).i16(1).i32(2_000_001).i32(0);
        let body = body.i32(1).i32(2).i32(3).text("bear_cub").done();
        let seen = monsters(&body).unwrap();
        assert_eq!(seen[&2_000_001].species, "bear_cub");
        assert_eq!(seen[&2_000_001].point, Point { x: 1, y: 2, z: 3 });
        assert!(monsters(&body[..20]).is_err());
    }

    #[test]
    fn frames_round_trip_and_reject_damage() {
        let mut bytes = frame(request::GATHER, 7, &Body::default().i32(12).done());
        let (kind, sequence, payload) = unframe(&bytes).unwrap();
        assert_eq!((kind, sequence), (request::GATHER, 7));
        assert_eq!(payload, 12_i32.to_be_bytes());
        bytes[9] ^= 1;
        assert!(unframe(&bytes).is_err());
        assert!(unframe(&bytes[..4]).is_err());
    }

    fn item(body: Body, slot: &str, key: &str, count: i32) -> Body {
        body.text(slot)
            .i64(5)
            .text(key)
            .i32(1)
            .i32(count)
            .i32(0)
            .u8(2)
            .text("Smith")
    }

    #[test]
    fn reads_the_bag_with_its_ground_loot_and_message() {
        let body = Body::default().u8(0).i64(9).i64(1).i64(120).i64(0).i64(0);
        // One yield list with two numbers.
        let body = body.u8(1).u8(0).u8(2).i32(1).i32(2);
        let body = item(body.u8(0).u8(1), "3", "wood_log", 14);
        let body = body.u8(0).u8(0);
        let body = body.u8(0).u8(1).i64(44).u8(0).text("town");
        let body = body.i32(1).i32(2).i32(3).i32(0).i32(0).i32(0);
        let body = body.i64(0).i32(6).text("Not enough gold.").u8(0);
        let (bag, message) = inventory(&body.done()).unwrap();
        assert_eq!((bag.rev, bag.gold), (9, 120));
        assert_eq!(bag.count("wood_log"), 14);
        assert_eq!(bag.drops[&44].point, Point { x: 1, y: 2, z: 3 });
        assert_eq!(message, "Not enough gold.");
    }

    #[test]
    fn worn_gear_is_not_carried() {
        let mut bag = Bag::default();
        let axe = Item {
            uid: 1,
            key: "woodcutting_axe".into(),
            tier: 1,
            count: 1,
        };
        bag.slots.insert("main_hand".into(), axe.clone());
        assert_eq!(bag.count("woodcutting_axe"), 0);
        bag.slots.insert("12".into(), axe);
        assert_eq!(bag.count("woodcutting_axe"), 1);
    }

    #[test]
    fn combat_skips_effects_casts_and_windups() {
        let body = Body::default().i64(100).u8(255).u8(255);
        let body = body
            .u8(0)
            .u8(1)
            .i32(7)
            .i32(40)
            .i32(100)
            .i64(3)
            .u8(1 | 2 | 4 | 8);
        let body = body.text("Alder").u8(0).u8(1).text("slow");
        let body = body.i32(1).i32(1).i64(2).i32(0).i64(3).i64(4);
        let body = body.i32(1).text("hit").i64(1).i64(2).i64(3);
        let body = body.text("slam").i64(1).i64(2).i64(3).i64(0).u8(1).i64(0);
        let body = body.u8(1).u8(0).u8(0).u8(0).u8(0).u8(0).u8(0).i64(0);
        let frame = combat(&body.text("Resource depleted").done()).unwrap();
        assert!(frame.nodes.is_none());
        assert_eq!(frame.heroes[&7].hp, 40);
        assert_eq!(frame.message, "Resource depleted");
    }
}
