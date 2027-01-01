//! Hunting monsters for their essence.

use std::time::Duration;

use rand::Rng;
use rand::seq::IndexedRandom;
use tokio::time::Instant;

use crate::client::{Act, Stop, View};
use crate::guide;
use crate::party;
use crate::wire::Point;
use crate::worker::{BOSS_HEALTH, WELL, Worker, is_chest};

/// Attack from here; the server walks the last metres.
const APPROACH: f64 = 9.0;
/// Monsters this close to the prey are likely to join in.
const COMPANY: f64 = 9.0;

/// How long hunters wait next to a monster for enough others.
const COMPANIONS: Duration = Duration::from_secs(40);
/// The same while others are on their way to this map.
const EXPECTED: Duration = Duration::from_secs(150);

/// How a fight ended.
#[derive(Debug, PartialEq, Eq)]
pub enum Fight {
    Won,
    /// The monster cannot be reached or attacked.
    Pointless,
    Losing,
}

/// How tempting a monster is. Close and lonely ones are best.
fn appeal(distance: f64, range: f64, company: usize, respect: f64) -> f64 {
    let crowd = (1.0 + company as f64).powi(2);
    ((-distance / range).exp() * respect / crowd).max(1e-9)
}

/// Whether to give up a fight. `crowd` counts the monsters attacking.
fn losing(own: f64, caution: f64, enemy: f64, crowd: usize) -> bool {
    // One more hit finishes it, so finish it.
    let nearly_won = crowd < 2 && enemy < own * 0.5;
    crowd > 3 || (own < caution && !nearly_won)
}

/// Living monsters near a place, without the prey.
fn company(view: &View, place: Point, prey: i64) -> Vec<&str> {
    view.monsters
        .iter()
        .filter(|(id, status)| **id != prey && status.hp > 0)
        .filter_map(|(id, _)| view.prey.get(id))
        .filter(|other| !is_chest(&other.species) && other.point.distance(place) < COMPANY)
        .map(|other| other.species.as_str())
        .collect()
}

impl Worker<'_> {
    /// `harmless` leaves only monsters that do not hit back.
    fn pick_prey(&mut self, harmless: bool) -> Option<i64> {
        self.forget_old_trouble();
        let view = &self.client.view;
        let feared = self.feared_here();
        let guide = guide::current();
        let strength = self.strength();
        let map = crate::REGIONS[usize::from(view.region) - 1];
        let best = guide.ground(map, strength, &view.book).max(1.0);
        let choices: Vec<(i64, f64)> = view
            .prey
            .iter()
            .filter_map(|(id, prey)| {
                let status = view.monster(*id)?;
                // Leave other people's fights alone.
                let free = status.target == 0 || status.target == view.id;
                let suitable = (!harmless || !view.monsters.contains_key(id))
                    && status.max <= BOSS_HEALTH
                    && !is_chest(&prey.species)
                    && !self.skipped.contains_key(id)
                    && !feared.iter().any(|spot| spot.distance(prey.point) < 14.0);
                // Better prey is worth a few more steps. What the gear cannot
                // handle is left alone.
                // Bosses are not in the guide.
                let gain = guide.gain(&prey.species, map, strength, &view.book);
                let unknown = if guide.is_empty() { 1.0 } else { 0.0 };
                let worth = gain.map_or(unknown, |gain| gain / best);
                if !(free && suitable && worth > 0.0) {
                    return None;
                }
                let others = company(view, prey.point, *id);
                let others_join = others.iter().copied();
                let survives = guide.survives(&prey.species, map, others_join, strength);
                survives.then(|| {
                    let respect = self.respect.get(&prey.species).copied().unwrap_or(1.0);
                    let odds = appeal(
                        view.position.distance(prey.point),
                        self.persona.range,
                        others.len(),
                        respect,
                    );
                    (*id, odds * worth)
                })
            })
            .collect();
        choices
            .choose_weighted(&mut self.random, |(_, odds)| *odds)
            .ok()
            .map(|(id, _)| *id)
    }

    /// A monster worth a team that stands close and alone, and its place.
    fn pick_for_team(&self) -> Option<(i64, Point)> {
        let view = &self.client.view;
        let guide = guide::current();
        let strength = self.strength();
        let map = crate::REGIONS[usize::from(view.region) - 1];
        let feared = self.feared_here();
        let odds = |(id, prey): (&i64, &crate::wire::Prey)| {
            let status = view.monster(*id)?;
            let free = status.target == 0
                && !self.skipped.contains_key(id)
                && !feared.iter().any(|spot| spot.distance(prey.point) < 14.0);
            let gain = guide.team_gain(&prey.species, map, strength, &view.book);
            if !free || gain <= 0.0 {
                return None;
            }
            let all = company(view, prey.point, *id);
            let team = strength.joined(strength.power() * guide::TEAM as f64);
            let others = all.iter().copied();
            if !guide.survives(&prey.species, map, others, team) {
                return None;
            }
            let distance = view.position.distance(prey.point);
            Some((*id, prey.point, gain * (-distance / 40.0).exp()))
        };
        view.prey
            .iter()
            .filter_map(odds)
            .max_by(|a, b| a.2.total_cmp(&b.2))
            .map(|(id, place, _)| (id, place))
    }

    /// Whether company pays better here than hunting alone.
    fn wants_company(&self) -> bool {
        let view = &self.client.view;
        let guide = guide::current();
        let strength = self.strength();
        let map = crate::REGIONS[usize::from(view.region) - 1];
        guide.team_ground(map, strength, &view.book) > guide.ground(map, strength, &view.book)
    }

    /// Meet others next to a monster that is too strong for one, and attack it
    /// together.
    async fn hunt_together(&mut self) -> Act<()> {
        self.forget_old_trouble();
        let view = &self.client.view;
        let strength = self.strength();
        let (region, here) = (view.region, view.position);
        let pick = || self.pick_for_team();
        let Some(seat) = party::join(self.name, region, here, strength.power(), pick) else {
            self.say("looking for monsters");
            if self.random.random_bool(0.2) {
                self.move_on();
            }
            return self.rest(10.0).await;
        };
        let target = seat.target;
        let Some(prey) = self.client.view.prey.get(&target).cloned() else {
            self.skip(target);
            return self.hesitate(1.0).await;
        };
        let name = pretty(&prey.species);
        self.say(match seat.others {
            0 => format!("calling others to a {name}"),
            count => format!("joining {count} others at a {name}"),
        });
        // Never stand on it: only an attack should wake it.
        let near = self.random.random_range(4.0..APPROACH);
        if self.client.view.position.distance(prey.point) > near
            && !self.walk(prey.point, near).await?
        {
            self.skip(target);
            return self.hesitate(0.6).await;
        }
        seat.arrive();
        let guide = guide::current();
        let map = crate::REGIONS[usize::from(region) - 1];
        let waiting = Instant::now();
        while !seat.started() {
            let free = self
                .client
                .view
                .monster(target)
                .is_some_and(|status| status.target == 0);
            if !free {
                self.skip(target);
                return Ok(());
            }
            let together = self.strength().joined(seat.power());
            if guide.enough(&prey.species, map, together) {
                seat.start();
                break;
            }
            let patience = if party::planned(self.name, region) > 0 {
                EXPECTED
            } else {
                COMPANIONS
            };
            if waiting.elapsed() > patience {
                self.say(format!("nobody came to the {name}"));
                self.skip(target);
                let luck = self.luck.entry(region).or_insert(1.0);
                *luck = (*luck * 0.8).max(0.05);
                if self.random.random_bool(0.3) {
                    self.move_on();
                }
                return self.hesitate(1.0).await;
            }
            self.client.pause(Duration::from_millis(300)).await?;
        }
        self.say(format!("fighting a {name} together"));
        self.battle(target, &prey.species, false).await
    }

    /// Remember how a fight with this kind of monster went.
    fn judge(&mut self, species: &str, change: f64) {
        let respect = self.respect.entry(species.to_string()).or_insert(1.0);
        *respect = (*respect * change).clamp(0.02, 3.0);
        // And how this map treats it.
        let luck = self.luck.entry(self.client.view.region).or_insert(1.0);
        *luck = (*luck * change).clamp(0.05, 2.0);
    }

    pub async fn hunt(&mut self) -> Act<()> {
        self.hunt_for(false).await
    }

    /// Without gold for a tool or a weapon: every monster carries a few coins,
    /// and the harmless ones can be beaten with bare hands.
    pub async fn earn_coins(&mut self) -> Act<()> {
        if self.pick_prey(true).is_none() {
            self.say("out of gold, waiting for a sale");
            return self.rest(60.0).await;
        }
        self.hunt_for(true).await
    }

    async fn hunt_for(&mut self, harmless: bool) -> Act<()> {
        if self.random.random_bool(self.persona.idleness) {
            self.rest(15.0).await?;
        }
        if !harmless && self.wants_company() {
            return self.hunt_together().await;
        }
        let Some(target) = self.pick_prey(harmless) else {
            self.say("looking for monsters");
            if self.random.random_bool(0.2) {
                self.move_on();
            }
            return self.rest(10.0).await;
        };
        let prey = self.client.view.prey[&target].clone();
        if self.client.view.position.distance(prey.point) > APPROACH * 2.0 {
            self.say(format!("walking to a {}", pretty(&prey.species)));
            let near = self.random.random_range(APPROACH..APPROACH * 1.8);
            if !self.walk(prey.point, near).await? {
                self.skip(target);
            }
            // It may have wandered off or been taken meanwhile.
            return self.hesitate(0.6).await;
        }
        self.say(format!("fighting a {}", pretty(&prey.species)));
        self.battle(target, &prey.species, harmless).await
    }

    /// Fight, learn from how it went, and loot.
    async fn battle(&mut self, target: i64, species: &str, harmless: bool) -> Act<()> {
        self.client.alert = false;
        let (started, health) = (Instant::now(), self.client.view.health().hp);
        let result = self.fight(target, true).await;
        let view = &self.client.view;
        let lost = health - view.health().hp.max(0);
        let others = view.attackers().iter().any(|id| *id != target);
        if lost > 0 && !others {
            guide::learn(species, f64::from(lost), started.elapsed().as_secs_f64());
        }
        let outcome = match result {
            Err(Stop::Dead) => {
                self.judge(species, 0.3);
                return Err(Stop::Dead);
            }
            outcome => outcome?,
        };
        match outcome {
            Fight::Pointless => {
                self.skip(target);
                self.hesitate(1.0).await
            }
            Fight::Losing => {
                self.judge(species, 0.5);
                self.flee().await
            }
            Fight::Won => {
                self.judge(species, 1.1);
                if harmless {
                    self.collect(true).await?;
                }
                self.after_fight().await
            }
        }
    }

    /// Deal with anything else that is attacking, then loot and catch breath.
    pub async fn after_fight(&mut self) -> Act<()> {
        while let Some(next) = self.client.view.attackers().first().copied() {
            match self.fight(next, true).await? {
                Fight::Won => {}
                Fight::Pointless => break,
                Fight::Losing => return self.flee().await,
            }
        }
        if self.trade.source == crate::trade::Source::Monsters {
            self.collect(false).await?;
            let (have, raw) = (
                self.client.view.bag.count(self.trade.raw),
                self.trade.plural,
            );
            self.say(format!("won a fight, {have} of {} {raw}", self.load));
        } else {
            self.say("fought off a monster");
        }
        if !self.rested() {
            self.say("catching breath after the fight");
            return self.recuperate().await;
        }
        self.hesitate(1.0).await
    }

    /// Rest in the open. When something attacks, fight it only while that goes well.
    async fn recuperate(&mut self) -> Act<()> {
        let end = Instant::now() + Duration::from_secs(120);
        while Instant::now() < end && self.client.view.share() < WELL {
            let Some(next) = self.client.view.attackers().first().copied() else {
                self.client.pause(Duration::from_secs(1)).await?;
                continue;
            };
            if self.fight(next, true).await? != Fight::Won {
                return self.flee().await;
            }
        }
        self.hesitate(1.0).await
    }

    /// Fight one monster. Every swing is a click, like in the game.
    pub async fn fight(&mut self, target: i64, may_flee: bool) -> Act<Fight> {
        let started = Instant::now();
        let mut hit = Instant::now();
        let mut health = i32::MAX;
        let mut skill = Instant::now() + self.persona.hesitate(&mut self.random, 1.5);
        self.client.view.notice.clear();
        loop {
            let view = &self.client.view;
            let Some(status) = view.monster(target) else {
                return Ok(Fight::Won);
            };
            if status.hp < health {
                (health, hit) = (status.hp, Instant::now());
            }
            let crowd = view.attackers().len();
            if may_flee && losing(view.share(), self.persona.caution, status.share(), crowd) {
                return Ok(Fight::Losing);
            }
            // Out of reach, behind a wall, or this is a safe zone.
            if hit.elapsed() > Duration::from_secs(12)
                || started.elapsed() > Duration::from_secs(90)
            {
                return Ok(Fight::Pointless);
            }
            if view.notice == "Target unavailable" || view.notice.starts_with("Leave the safe zone")
            {
                return Ok(Fight::Pointless);
            }
            let close = view
                .prey
                .get(&target)
                .is_some_and(|prey| view.position.distance(prey.point) < 4.0);
            if close && Instant::now() >= skill {
                // The weapon mostly, sometimes the shield or the leg armour.
                let slot = *[1, 1, 1, 2, 5].choose(&mut self.random).unwrap_or(&1);
                self.client.skill(slot, target).await?;
                skill = Instant::now() + self.persona.hesitate(&mut self.random, 3.0);
            } else {
                self.client.attack(target).await?;
            }
            let pause = self.random.random_range(350..750);
            self.client.pause(Duration::from_millis(pause)).await?;
        }
    }
}

fn pretty(species: &str) -> String {
    species
        .trim_end_matches(|letter: char| letter.is_ascii_digit())
        .replace('_', " ")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn gives_up_only_when_it_is_losing() {
        assert!(!losing(0.8, 0.4, 1.0, 2));
        assert!(losing(0.3, 0.4, 0.9, 1));
        assert!(!losing(0.3, 0.4, 0.05, 1));
        assert!(losing(0.3, 0.4, 0.05, 2));
        assert!(losing(1.0, 0.4, 0.05, 4));
    }

    #[test]
    fn prefers_close_lonely_and_beatable_monsters() {
        let usual = appeal(10.0, 20.0, 0, 1.0);
        assert!(usual > appeal(40.0, 20.0, 0, 1.0));
        assert!(usual > appeal(10.0, 20.0, 2, 1.0));
        assert!(usual > appeal(10.0, 20.0, 0, 0.3));
        assert!(appeal(900.0, 20.0, 9, 0.02) > 0.0);
        assert_eq!(pretty("cinder_eye"), "cinder eye");
        assert_eq!(pretty("golem2"), "golem");
    }
}
