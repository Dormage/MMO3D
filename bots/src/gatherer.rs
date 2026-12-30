//! Working resource nodes: trees and rocks.

use std::time::Duration;

use rand::Rng;
use rand::seq::IndexedRandom;

use crate::client::{Act, View};
use crate::wire::{Node, Point};
use crate::worker::{BOSS_HEALTH, Worker, is_chest};

/// The server walks a hero to a node from this far away, in metres.
const REACH: f64 = 40.0;

/// Closer nodes are likelier, taken ones are left alone, and so are places
/// where the bot was killed lately.
fn weight(node: &Node, from: Point, range: f64, feared: &[Point]) -> f64 {
    if node.worker != 0 {
        return 0.0;
    }
    if feared.iter().any(|spot| spot.distance(node.point) < 18.0) {
        return 0.0;
    }
    (-node.point.distance(from) / range).exp().max(1e-9)
}

/// How quiet a place is: 1 without monsters, less with every one nearby.
fn calm(view: &View, place: Point) -> f64 {
    let danger: f64 = view
        .prey
        .iter()
        .filter(|(_, monster)| !is_chest(&monster.species))
        .filter_map(|(id, monster)| {
            let status = view.monsters.get(id).filter(|status| status.hp > 0)?;
            let boss = status.max > BOSS_HEALTH;
            let reach = if boss { 22.0 } else { 11.0 };
            (monster.point.distance(place) < reach).then_some(if boss { 8.0 } else { 1.0 })
        })
        .sum();
    (1.0 + danger).powi(-2)
}

impl Worker<'_> {
    fn pick_node(&mut self, kind: &str) -> Option<Node> {
        self.forget_old_trouble();
        let view = &self.client.view;
        let feared = self.feared_here();
        let nodes: Vec<(&Node, f64)> = view
            .nodes
            .values()
            .filter(|node| !self.skipped.contains_key(&node.id))
            .map(|node| {
                let odds = {
                    if node.kind != kind {
                        0.0
                    } else {
                        weight(node, view.position, self.persona.range, &feared)
                            * calm(view, node.point)
                    }
                };
                (node, odds)
            })
            .filter(|(_, odds)| *odds > 0.0)
            .collect();
        nodes
            .choose_weighted(&mut self.random, |(_, odds)| *odds)
            .ok()
            .map(|(node, _)| (*node).clone())
    }

    pub async fn gather(&mut self, kind: &str) -> Act<()> {
        if self.random.random_bool(self.persona.idleness) {
            self.rest(20.0).await?;
        }
        let Some(node) = self.pick_node(kind) else {
            self.say(match kind {
                "wood" => "waiting for a free tree",
                _ => "waiting for a free rock",
            });
            return self.rest(10.0).await;
        };
        let (id, me) = (node.id, self.client.view.id);
        if self.client.view.position.distance(node.point) > REACH {
            self.say(match kind {
                "wood" => "walking to the trees",
                _ => "walking to the ore",
            });
            // Stop at a random distance and look around before choosing again.
            let near = self.random.random_range(6.0..16.0);
            if !self.walk(node.point, near).await? {
                self.skip(id);
            }
            return self.hesitate(1.0).await;
        }
        self.hesitate(0.8).await?;
        self.client.gather(id).await?;
        // The server walks the hero there, then takes about 12 seconds.
        let started = self
            .client
            .until(Duration::from_secs(25), |view| {
                !view.notice.is_empty() || view.nodes.get(&id).is_none_or(|node| node.worker != 0)
            })
            .await?;
        let mine = |node: Option<&Node>| node.is_some_and(|node| node.worker == me);
        if !started || !mine(self.client.view.nodes.get(&id)) {
            self.skip(id);
            return self.hesitate(1.0).await;
        }
        self.client
            .until(Duration::from_secs(40), |view| !mine(view.nodes.get(&id)))
            .await?;
        if self.client.view.nodes.contains_key(&id) {
            self.skip(id);
            return Ok(());
        }
        self.collect(false).await?;
        let have = self.client.view.bag.count(self.trade.raw);
        let done = if kind == "wood" {
            "felled a tree"
        } else {
            "mined a rock"
        };
        self.say(format!(
            "{done}, {have} of {} {}",
            self.load, self.trade.plural
        ));
        self.hesitate(1.0).await
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::wire::{Prey, Status};

    #[test]
    fn avoids_monsters_and_bosses_most() {
        let mut view = View::default();
        let mut add = |id: i64, x: i32, max: i32| {
            let point = Point { x, y: 0, z: 0 };
            let species = "bear".to_string();
            view.prey.insert(id, Prey { species, point });
            let status = Status {
                hp: max,
                max,
                target: 0,
            };
            view.monsters.insert(id, status);
        };
        add(1, 50_000, 100);
        add(2, 100_000, 9000);
        let at = |x: i32| calm(&view, Point { x, y: 0, z: 0 });
        assert_eq!(at(0), 1.0);
        assert!(at(55_000) < 0.5);
        assert!(at(115_000) < at(55_000));
    }

    #[test]
    fn prefers_near_free_and_safe_nodes() {
        let node = |x: i32, worker: i64| Node {
            id: 1,
            kind: "wood".to_string(),
            worker,
            point: Point { x, y: 0, z: 0 },
        };
        let here = Point::default();
        let odds = |node: &Node, feared: &[Point]| weight(node, here, 20.0, feared);
        let near = node(5000, 0);
        assert!(odds(&near, &[]) > odds(&node(60_000, 0), &[]));
        assert!(odds(&node(900_000, 0), &[]) > 0.0);
        assert_eq!(odds(&node(5000, 8), &[]), 0.0);
        assert_eq!(
            odds(
                &near,
                &[Point {
                    x: 9000,
                    y: 0,
                    z: 0
                }]
            ),
            0.0
        );
    }
}
