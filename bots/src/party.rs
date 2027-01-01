//! Hunters that are too weak for a monster meet next to it and attack together.
//! All bots run in one program, so they find each other on a shared board.

use std::collections::BTreeMap;
use std::sync::{LazyLock, Mutex};
use std::time::Duration;

use tokio::time::Instant;

use crate::wire::Point;

/// The most hunters after one monster.
const SIZE: usize = 5;
/// Nobody joins a party that is older than this.
const FRESH: Duration = Duration::from_secs(150);
/// How far somebody walks to join one, in metres.
const NEAR: f64 = 260.0;

#[derive(Debug)]
struct Party {
    map: u8,
    target: i64,
    place: Point,
    /// How hard each one hits, and whether it stands next to the monster.
    members: BTreeMap<String, (f64, bool)>,
    started: bool,
    since: Instant,
}

#[derive(Debug, Default)]
struct Board {
    parties: Vec<Party>,
    /// Where hunters went to find company.
    plans: BTreeMap<String, u8>,
}

static BOARD: LazyLock<Mutex<Board>> = LazyLock::new(Mutex::default);

impl Board {
    /// The closest party on this map that still takes somebody.
    fn open(&mut self, name: &str, map: u8, here: Point) -> Option<&mut Party> {
        self.parties
            .iter_mut()
            .filter(|it| it.map == map && !it.started && it.since.elapsed() < FRESH)
            .filter(|it| it.members.len() < SIZE && !it.members.contains_key(name))
            .filter(|it| it.place.distance(here) < NEAR)
            .min_by(|a, b| {
                let far = |it: &Party| it.place.distance(here);
                far(a).total_cmp(&far(b))
            })
    }

    fn leave(&mut self, name: &str) {
        for party in &mut self.parties {
            party.members.remove(name);
        }
        self.parties.retain(|party| !party.members.is_empty());
    }
}

/// A place in a party. Dropping it means leaving.
#[derive(Debug)]
pub struct Seat {
    name: String,
    pub target: i64,
    /// How many were there before.
    pub others: usize,
}

impl Drop for Seat {
    fn drop(&mut self) {
        BOARD.lock().unwrap().leave(&self.name);
    }
}

impl Seat {
    fn party<T>(&self, look: impl FnOnce(&mut Party) -> T) -> Option<T> {
        let mut board = BOARD.lock().unwrap();
        let mut parties = board.parties.iter_mut();
        let mine = parties.find(|it| it.members.contains_key(&self.name))?;
        Some(look(mine))
    }

    /// Tell the others that it is next to the monster.
    pub fn arrive(&self) {
        self.party(|party| {
            if let Some((_, ready)) = party.members.get_mut(&self.name) {
                *ready = true;
            }
        });
    }

    /// How hard everybody who is there hits together.
    pub fn power(&self) -> f64 {
        let there = |party: &mut Party| {
            let ready = party.members.values().filter(|(_, ready)| *ready);
            ready.map(|(power, _)| power).sum()
        };
        self.party(there).unwrap_or(0.0)
    }

    /// Everybody attacks now.
    pub fn start(&self) {
        self.party(|party| party.started = true);
    }

    pub fn started(&self) -> bool {
        self.party(|party| party.started).unwrap_or(false)
    }
}

/// Join a party nearby, or gather one around the monster that `pick` names.
pub fn join(
    name: &str,
    map: u8,
    here: Point,
    power: f64,
    pick: impl FnOnce() -> Option<(i64, Point)>,
) -> Option<Seat> {
    let mut board = BOARD.lock().unwrap();
    board.leave(name);
    let seat = |target, others| Seat {
        name: name.to_string(),
        target,
        others,
    };
    if let Some(party) = board.open(name, map, here) {
        let others = party.members.len();
        party.members.insert(name.to_string(), (power, false));
        return Some(seat(party.target, others));
    }
    let (target, place) = pick()?;
    board.parties.push(Party {
        map,
        target,
        place,
        members: BTreeMap::from([(name.to_string(), (power, false))]),
        started: false,
        since: Instant::now(),
    });
    Some(seat(target, 0))
}

/// Remember where somebody went to find company, or that it no longer looks.
pub fn plan(name: &str, map: Option<u8>) {
    let mut board = BOARD.lock().unwrap();
    match map {
        Some(map) => board.plans.insert(name.to_string(), map),
        None => board.plans.remove(name),
    };
}

/// How many others look for company on a map.
pub fn planned(name: &str, map: u8) -> usize {
    let board = BOARD.lock().unwrap();
    let others = board.plans.iter().filter(|(other, _)| *other != name);
    others.filter(|(_, place)| **place == map).count()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn at(x: i32) -> Point {
        Point {
            x: x * 1000,
            y: 0,
            z: 0,
        }
    }

    #[tokio::test]
    async fn hunters_gather_and_start_together() {
        // A map no other test uses.
        let map = 200;
        let join = |name: &str, x: i32, pick: Option<i64>| {
            join(name, map, at(x), 8.0, || pick.map(|id| (id, at(x))))
        };
        assert!(join("Ana", 0, None).is_none());
        let ana = join("Ana", 0, Some(7)).unwrap();
        // Bor joins instead of picking its own, Cid is too far away.
        let bor = join("Bor", 20, Some(8)).unwrap();
        let cid = join("Cid", 500, Some(9)).unwrap();
        assert_eq!((bor.target, bor.others, cid.target), (7, 1, 9));
        ana.arrive();
        assert_eq!((ana.power(), cid.power()), (8.0, 0.0));
        bor.arrive();
        assert_eq!(ana.power(), 16.0);
        assert!(!bor.started());
        ana.start();
        assert!(bor.started() && !cid.started());
        // Nobody joins a running fight, and an empty party is gone.
        let dan = join("Dan", 1, Some(5)).unwrap();
        assert_eq!(dan.target, 5);
        drop((ana, bor, cid));
        assert_eq!(dan.power(), 0.0);
        drop(dan);
        assert!(!BOARD.lock().unwrap().parties.iter().any(|it| it.map == map));
    }

    #[test]
    fn hunters_know_where_company_is() {
        plan("Eva", Some(201));
        plan("Fil", Some(201));
        assert_eq!((planned("Eva", 201), planned("Gal", 201)), (1, 2));
        plan("Eva", None);
        assert_eq!(planned("Gal", 201), 1);
    }
}
