//! Heroes chasing other heroes over the real ground, tick by tick.

use std::sync::Arc;

use super::tests::{drain, sim_with_regions};
use crate::events::{CombatEvent, Engine, Event, Metrics, TickEvent};
use crate::game::combat::core::geometry::distance;
use crate::game::combat::core::stats::Stat;
use crate::game::combat::state::actor::Combatant;
use crate::game::models::movement::MovementOwner;
use crate::game::models::nav::Point;
use crate::game::models::session::Session;
use crate::game::services::inventory;
use crate::ids::ConnId;
use crate::sim::state::Sim;

const HUNTER: i64 = 1;
const RUNNER: i64 = 2;

struct Scene {
    sim: Sim,
    engine: Engine,
    goal: Point,
}

/// Two heroes `gap` metres apart, with a long straight run ahead of them.
fn scene(gap: f64, weapon: &str) -> Scene {
    let mut sim = sim_with_regions(&["pines"]);
    for id in [HUNTER, RUNNER] {
        let _ = sim.world.spawn(id, "pines");
    }
    let ground = sim.world.map("pines").unwrap().reachable_ground();
    let open = |sim: &Sim, from: Point, to: Point| {
        sim.world.clear("pines", from, to) && !sim.world.in_safe_zone("pines", from)
    };
    let (start, ahead, goal) = ground
        .iter()
        .step_by(97)
        .find_map(|start| {
            let goal = ground.iter().find(|to| {
                (45.0..60.0).contains(&distance(*start, **to)) && open(&sim, *start, **to)
            })?;
            let full = distance(*start, *goal);
            let ahead = ground.iter().find(|at| {
                (distance(*start, **at) - gap).abs() < 0.4
                    && (distance(**at, *goal) + gap - full).abs() < 0.4
            })?;
            (!sim.world.in_safe_zone("pines", *goal)).then_some((*start, *ahead, *goal))
        })
        .expect("open ground");
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for (id, at) in [(HUNTER, start), (RUNNER, ahead)] {
        assert!(sim.world.teleport_point(id, at, 0));
        let mut hero = Combatant::new_hero(id, "Hero", Some(at));
        hero.region = Some("pines".to_string());
        hero.abilities.insert(0, weapon.to_string());
        hero.stats.set_base(Stat::MaxHp, 100_000);
        hero.hp = 100_000;
        sim.combat.insert_actor(hero);
        sim.sessions.insert(
            ConnId(id as u64),
            Session::new(
                ConnId(id as u64),
                1,
                "user".to_string(),
                id,
                "Hero".to_string(),
                "pines".to_string(),
                0,
            ),
        );
        engine.enqueue(Event::Combat(CombatEvent::HeroUpdateDue { actor: id }));
    }
    Scene { sim, engine, goal }
}

impl Scene {
    fn run(&mut self, until: u64, mut each: impl FnMut(&Sim)) {
        while self.sim.tick < until {
            self.sim.tick += 1;
            self.sim.now_ms += 10;
            let tick = self.sim.tick;
            self.engine.enqueue(Event::Tick(TickEvent::Tick { tick }));
            drain(&mut self.sim, &mut self.engine, tick);
            each(&self.sim);
        }
    }

    fn walk(&mut self, id: i64) {
        let tick = self.sim.tick as i64;
        let goal = self.goal.horizontal();
        let events = crate::events::handlers::movement::manual_move(&mut self.sim, id, goal, tick);
        for event in events.expect("walk accepted") {
            self.engine.enqueue(event);
        }
    }

    fn click(&mut self) {
        self.engine
            .enqueue(Event::Combat(CombatEvent::TargetRequested {
                conn: None,
                sequence: 0,
                actor: HUNTER,
                target: RUNNER,
                action_id: None,
            }));
    }

    fn skill(&mut self, key: &str) {
        let hero = self.sim.combat.actor_mut(HUNTER).unwrap();
        hero.abilities.insert(6, key.to_string());
        let events =
            super::use_gear_skill::handle(&mut self.sim, ConnId(1), 1, 6, 0, 0, None).unwrap();
        assert!(!self.sim.sessions[&ConnId(1)].rejected);
        for event in events {
            self.engine.enqueue(event);
        }
    }

    fn gap(&self) -> f64 {
        let at = |id| self.sim.world.position(id).unwrap();
        distance(at(HUNTER), at(RUNNER))
    }

    fn hits(&self) -> i32 {
        100_000 - self.sim.combat.actor(RUNNER).unwrap().hp
    }
}

#[test]
fn a_started_swing_lands_on_a_running_player() {
    for (weapon, gap) in [
        ("auto_attack_longsword_t1", 1.8),
        ("auto_attack_long_spear_t1", 2.8),
        ("auto_attack_great_bow_t1", 6.5),
    ] {
        let mut scene = scene(gap, weapon);
        scene.walk(RUNNER);
        scene.click();
        scene.run(110, |_| {});
        assert!(scene.hits() > 0, "{weapon} missed at {:.1} m", scene.gap());
    }
}

#[test]
fn one_click_keeps_chasing_a_running_player() {
    let mut scene = scene(4.0, "auto_attack_longsword_t1");
    let hunter = scene.sim.combat.actor_mut(HUNTER).unwrap();
    hunter.stats.set_base(Stat::MoveSpeed, 150);
    scene.walk(RUNNER);
    scene.click();
    let mut swings = 0;
    let mut last = None;
    scene.run(1000, |sim| {
        let hero = sim.combat.actor(HUNTER).unwrap();
        assert_eq!(hero.target, Some(RUNNER), "lost at {}", sim.tick);
        let id = hero.action.as_ref().map(|action| action.id);
        if id.is_some() && id != last {
            swings += 1;
            last = id;
        }
    });
    println!("{swings} swings, damage {}", scene.hits());
    assert!(swings >= 4, "only {swings} swings");
}

#[test]
fn walking_away_ends_the_attack() {
    let mut scene = scene(1.8, "auto_attack_longsword_t1");
    scene.click();
    scene.run(10, |_| {});
    scene.walk(HUNTER);
    scene.run(60, |_| {});
    let hits = scene.hits();
    assert!(hits > 0);
    scene.run(900, |_| {});
    // The target may only heal.
    assert!(scene.hits() <= hits);
}

#[test]
fn quick_skills_do_not_end_a_walk() {
    for key in [
        "pboots_charge_t1",
        "mboots_run_away_t1",
        "lboots_dash_t1",
        "shoes_blink_t1",
    ] {
        let mut scene = scene(4.0, "auto_attack_longsword_t1");
        scene.walk(HUNTER);
        scene.run(100, |_| {});
        scene.skill(key);
        scene.run(2500, |_| {});
        let end = scene.sim.world.position(HUNTER).unwrap();
        assert!(
            distance(end, scene.goal) < 1.0,
            "{key} stopped {:.1} m short",
            distance(end, scene.goal)
        );
    }
}

#[test]
fn quick_skills_do_not_end_a_chase() {
    for key in [
        "pboots_charge_t1",
        "mboots_run_away_t1",
        "lboots_dash_t1",
        "shoes_blink_t1",
    ] {
        let mut scene = scene(12.0, "auto_attack_longsword_t1");
        scene.walk(RUNNER);
        scene.click();
        scene.run(60, |_| {});
        scene.skill(key);
        scene.run(200, |_| {});
        let owner = scene.sim.world.snapshot(HUNTER).unwrap().owner;
        assert_eq!(owner, MovementOwner::CombatChase, "{key}");
        assert_eq!(scene.sim.combat.actor(HUNTER).unwrap().target, Some(RUNNER));
    }
}

#[test]
fn vanish_does_not_swing_by_itself() {
    let mut scene = scene(1.8, "auto_attack_longsword_t1");
    scene.click();
    scene.run(60, |_| {});
    scene.skill("tunic_vanish_t1");
    let hits = scene.hits();
    scene.run(300, |_| {});
    assert!(scene.hits() <= hits);
}

/// Kill a saved hero who carries `count` crafted swords with a bow, and return
/// what the killer can pick up.
fn loot_from_a_kill(count: usize) -> usize {
    let mut scene = scene(6.0, "auto_attack_great_bow_t1");
    let sim = &mut scene.sim;
    let mut ids = Vec::new();
    for name in ["Hunter", "Runner"] {
        sim.store
            .create_admin_account(name, Some("password"), Some(name))
            .unwrap();
        let id: i64 = sim
            .store
            .connect()
            .unwrap()
            .query_row("SELECT id FROM characters WHERE name=?1", [name], |row| {
                row.get(0)
            })
            .unwrap();
        ids.push(id);
    }
    assert_eq!(ids, [HUNTER, RUNNER]);
    let items = sim.catalogs.items.clone();
    for id in ids {
        let (mut inventory, mut next) = inventory::copy(sim, id).unwrap();
        next.slots.clear();
        for slot in 0..if id == RUNNER { count } else { 0 } {
            let mut sword = next.mint("katana", 2, 1, &items).unwrap();
            sword.instance_id = Some(format!("sword-{slot}"));
            sword.crafted_by = Some("Runner".to_string());
            next.slots.insert(slot.to_string(), sword);
        }
        inventory::commit(sim, &mut inventory, next, "craft", None).unwrap();
    }
    sim.combat.actor_mut(RUNNER).unwrap().hp = 5;
    scene.click();
    scene.run(200, |_| {});
    assert!(scene.sim.combat.actor(RUNNER).unwrap().dead);
    assert!(scene.sim.inventories[&RUNNER].bag.slots.is_empty());
    scene.sim.inventories[&HUNTER].bag.drops.len()
}

#[test]
fn a_bow_kill_leaves_half_the_load_for_the_hunter() {
    assert_eq!(loot_from_a_kill(8), 4);
    assert_eq!(loot_from_a_kill(0), 0);
    assert_eq!(loot_from_a_kill(1), 1);
}
