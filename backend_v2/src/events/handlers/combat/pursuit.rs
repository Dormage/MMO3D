//! Boss pursuit survey on the real maps.
//!
//! Each boss starts at its real spawn and is attacked from many places around
//! it. A boss that never lands a hit on a player standing still is stuck.
//!
//! Print every failure with:
//! `cargo test --release boss_pursuit_survey -- --ignored --nocapture`

use std::path::Path;
use std::sync::Arc;

use super::tests::{drain, sim_with_regions};
use crate::content::roster::{self, Rank, Roster};
use crate::events::{CombatEvent, Engine, Event, Metrics};
use crate::game::combat::core::actions::target_in_range;
use crate::game::combat::core::geometry::distance;
use crate::game::combat::state::actor::Combatant;
use crate::game::models::combat::Hero;
use crate::game::models::inventory::{Bag, Inventory};
use crate::game::models::nav::Point;
use crate::game::services::population::{MonsterPopulation, MonsterSpawnSpec};
use crate::sim::state::Sim;

const HERO: i64 = 1;
const BOW: f64 = 10.0;
/// Ticks a boss may take to reach the player before the survey reports it.
const LIMIT: u64 = 12_000;
/// Ticks a boss may stand still with a target. Giving up takes 210.
const STILL: u64 = 400;

#[derive(Debug)]
struct Chase {
    first_hit: Option<u64>,
    /// Seconds in which a bow could hit the boss before it hit back.
    shots: u32,
    resets: u32,
    /// Longest time in ticks the boss had a target but stood still.
    still: u64,
    end: Point,
}

fn chase(
    sim: &mut Sim,
    spec: &MonsterSpawnSpec,
    neighbours: &[MonsterSpawnSpec],
    at: Point,
    then: Option<Point>,
) -> Chase {
    let ids: Vec<i64> = sim.combat.actors.keys().copied().collect();
    for id in ids {
        sim.combat.remove_actor(id);
    }
    assert!(sim.world.teleport_point(HERO, at, 0));
    let mut hero = Combatant::new_hero(HERO, "Hero", Some(at));
    hero.region = Some(spec.region.clone());
    sim.combat.insert_actor(hero);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for spawn in neighbours.iter().chain([spec]) {
        engine.enqueue(Event::Combat(CombatEvent::MonsterSpawn {
            actor: spawn.id,
            species: spawn.species.clone(),
            region: spawn.region.clone(),
            point: spawn.point,
            aggro: if spawn.id == spec.id {
                spawn.aggro
            } else {
                0.0
            },
            leash: spawn.leash,
            wander: 0.0,
            arena_match: None,
        }));
    }
    let mut result = Chase {
        first_hit: None,
        shots: 0,
        resets: 0,
        still: 0,
        end: at,
    };
    let mut moved = (at, 0);
    let mut had_target = false;
    let mut then = then;
    let mut began = 0;
    for tick in 0..LIMIT * 2 {
        if tick - began > LIMIT {
            break;
        }
        sim.tick = tick;
        sim.now_ms += 10;
        if tick % 100 == 5 && target_in_range(sim, HERO, spec.id, BOW) {
            result.shots += 1;
            engine.enqueue(Event::Combat(CombatEvent::MonsterAggro {
                actor: spec.id,
                source: HERO,
            }));
        }
        // The first arrow always lands: the player shot from the open.
        if tick == 5 {
            engine.enqueue(Event::Combat(CombatEvent::MonsterAggro {
                actor: spec.id,
                source: HERO,
            }));
        }
        drain(sim, &mut engine, tick);
        let boss = sim.combat.actor(spec.id).unwrap();
        result.end = boss.point.unwrap();
        if had_target && boss.target.is_none() {
            result.resets += 1;
        }
        had_target = boss.target.is_some();
        if moved.0 != result.end || !had_target || boss.action.is_some() {
            moved = (result.end, tick);
        }
        result.still = result.still.max(tick - moved.1);
        let hero = sim.combat.actor_mut(HERO).unwrap();
        if hero.hp < hero.max_hp() {
            let Some(next) = then.take() else {
                result.first_hit = Some(tick - began);
                break;
            };
            // The boss found the player once. Now they slip behind something.
            hero.hp = hero.max_hp();
            hero.point = Some(next);
            hero.effects = Default::default();
            assert!(sim.world.teleport_point(HERO, next, tick as i64));
            (result.shots, result.resets, began) = (0, 0, tick);
            result.still = 0;
            moved.1 = tick;
        }
    }
    result
}

fn survey(region: &str, step: usize, crowd: bool) -> (usize, Vec<String>) {
    let mut sim = sim_with_regions(&[region]);
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let roster = Roster::load(roster::default_path(&root.join("data"))).unwrap();
    let catalogs = sim.catalogs.clone();
    // Copy the saved layouts so the test can never write to them.
    let edits = tempfile::tempdir().unwrap();
    for file in std::fs::read_dir(root.join("tests/world-edits")).unwrap() {
        let file = file.unwrap();
        std::fs::copy(file.path(), edits.path().join(file.file_name())).unwrap();
    }
    sim.monsters =
        MonsterPopulation::with_editor(&sim.world, &catalogs.monsters, edits.path()).unwrap();
    let mut spawns = sim.monsters.due(region, 0);
    if spawns.is_empty() {
        sim.monsters = MonsterPopulation::new(&sim.world, &catalogs.monsters);
        spawns = sim.monsters.due(region, 0);
    }
    let inventory = Inventory::new(HERO, Bag::default());
    sim.heroes
        .insert(HERO, Hero::new(HERO, &inventory, &sim.catalogs.items));
    let _ = sim.world.spawn(HERO, region);
    let ground = sim.world.map(region).unwrap().reachable_ground();
    let mut total = 0;
    let mut stuck = Vec::new();
    for spec in &spawns {
        if roster
            .row(&spec.species)
            .is_none_or(|row| row.rank != Rank::Boss)
        {
            continue;
        }
        let near: Vec<MonsterSpawnSpec> = if crowd {
            spawns
                .iter()
                .filter(|other| other.id != spec.id && distance(other.point, spec.point) < 30.0)
                .cloned()
                .collect()
        } else {
            Vec::new()
        };
        let reach = (spec.leash * 2.0).min(28.0);
        let places: Vec<Point> = ground
            .iter()
            .copied()
            .filter(|point| (3.0..reach).contains(&distance(*point, spec.point)))
            // Bosses give up on players in places closed to monsters.
            .filter(|point| {
                !sim.world
                    .monster_forbidden(region, Some(&spec.species), *point)
            })
            .step_by(step)
            .collect();
        for (index, at) in places.iter().copied().enumerate() {
            total += 1;
            // Every other run moves on to a place on another side.
            let then = (index % 2 == 1).then(|| places[(index * 7 + 3) % places.len()]);
            let run = chase(&mut sim, spec, &near, at, then);
            let at = then.unwrap_or(at);
            if run.first_hit.is_none() || run.still > STILL {
                stuck.push(format!(
                    "{region} {} moved {} leash {} home {:?} hero {:?} dist {:.0} shots {} resets {} still {} ended {:?} {:.1} m from hero",
                    spec.species, then.is_some(), spec.leash, spec.point, at, distance(spec.point, at),
                    run.shots, run.resets, run.still, run.end, distance(run.end, at),
                ));
            }
        }
    }
    (total, stuck)
}

#[test]
fn bosses_find_a_way_around_obstacles_and_other_monsters() {
    for region in ["pines", "island", "graveyard"] {
        let (total, stuck) = survey(region, 300, true);
        assert!(total > 20, "{region} only checked {total} places");
        assert!(stuck.is_empty(), "{stuck:#?}");
    }
}

#[test]
#[ignore = "cost of the thorough search, run by hand"]
fn pursuit_search_cost() {
    for region in ["pines", "island", "ruins2", "sobioor"] {
        let mut sim = sim_with_regions(&[region]);
        let ground = sim.world.map(region).unwrap().reachable_ground();
        let mut worst = std::time::Duration::ZERO;
        let (mut spent, mut runs) = (std::time::Duration::ZERO, 0);
        for index in 0..400 {
            let home = ground[index * 7919 % ground.len()];
            let Some(at) = ground
                .iter()
                .skip(index * 131 % ground.len())
                .find(|point| (15.0..28.0).contains(&distance(**point, home)))
            else {
                continue;
            };
            let start = std::time::Instant::now();
            let _ = sim
                .world
                .monster_route_within(region, None, home, *at, Some(home), 44.0);
            worst = worst.max(start.elapsed());
            spent += start.elapsed();
            runs += 1;
        }
        println!("{region}: worst {worst:?} mean {:?}", spent / runs.max(1));
    }
}

#[test]
#[ignore = "survey, run by hand"]
fn boss_pursuit_survey() {
    let step = std::env::var("STEP")
        .ok()
        .and_then(|value| value.parse().ok())
        .unwrap_or(40);
    let work: Vec<_> = crate::content::regions::ALL
        .iter()
        .filter(|region| **region != "dragon_lair")
        .flat_map(|region| [(*region, false), (*region, true)])
        .collect();
    std::thread::scope(|scope| {
        let runs: Vec<_> = work
            .into_iter()
            .map(|(region, crowd)| {
                scope.spawn(move || (region, crowd, survey(region, step, crowd)))
            })
            .collect();
        for run in runs {
            let (region, crowd, (total, stuck)) = run.join().unwrap();
            println!(
                "== {region} crowd={crowd}: {} of {total} stuck",
                stuck.len()
            );
            for line in stuck {
                println!("  {line}");
            }
        }
    });
}
