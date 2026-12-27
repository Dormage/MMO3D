//! Boss balance simulation.
//!
//! Teams of simulated heroes fight a boss through the real tick loop, with
//! the same inventory, movement, skill and damage code the live server runs.
//! Each hero plays well: it uses every useful skill on cooldown, steps out of
//! novas after a short reaction time, and ranged heroes back away from a boss
//! that has to walk up to them.
//!
//! Print the full table with:
//! `cargo test --release boss_balance_table -- --ignored --nocapture`

use std::collections::BTreeMap;
use std::sync::Arc;

use super::tests::{drain, sim_with_regions};
use crate::content::Catalogs;
use crate::content::combat::CombatCatalog;
use crate::content::roster::{self, Rank, Roster, RosterRow};
use crate::events::handlers::dispatch;
use crate::events::{CombatEvent, Engine, Event, Metrics, MovementEvent, TickEvent};
use crate::game::combat::monsters;
use crate::game::combat::raid;
use crate::game::models::combat::Hero;
use crate::game::models::inventory::{Bag, BagItem, Inventory};
use crate::game::models::nav::Point;
use crate::game::models::position::WorldPosition;
use crate::game::models::session::Session;
use crate::ids::ConnId;
use crate::sim::state::Sim;

const BOSS: i64 = 900_001;
/// Ticks between a boss starting a nova and a hero running from it.
const REACTION: u64 = 30;
const TIME_LIMIT: u64 = 60_000;

type Loadout = [(&'static str, &'static str); 9];

const KNIGHT: Loadout = [
    ("main_hand", "mace"),
    ("off_hand", "aspis"),
    ("helmet", "plate_helmet"),
    ("neck", "nullstone_amulet"),
    ("chest", "plate_chestplate"),
    ("legs", "plate_leggings"),
    ("boots", "plate_boots"),
    ("ring", "ironroot_ring"),
    ("ring2", "ashen_oath_ring"),
];
const REAPER: Loadout = [
    ("main_hand", "scythe"),
    ("off_hand", "round_shield"),
    ("helmet", "plate_helmet"),
    ("neck", "stormglass_amulet"),
    ("chest", "mail_hauberk"),
    ("legs", "plate_leggings"),
    ("boots", "mail_boots"),
    ("ring", "ashen_oath_ring"),
    ("ring2", "hollow_moon_ring"),
];
const PYRO: Loadout = [
    ("main_hand", "loop_staff"),
    ("off_hand", "aspis"),
    ("helmet", "cloth_hood"),
    ("neck", "sunward_amulet"),
    ("chest", "cloth_robe"),
    ("legs", "cloth_pants"),
    ("boots", "mail_boots"),
    ("ring", "brookglass_ring"),
    ("ring2", "embercoil_ring"),
];
const ARCHER: Loadout = [
    ("main_hand", "great_bow"),
    ("off_hand", "aspis"),
    ("helmet", "leather_helmet"),
    ("neck", "veilstitch_amulet"),
    ("chest", "mail_hauberk"),
    ("legs", "mail_leggings"),
    ("boots", "mail_boots"),
    ("ring", "ashen_oath_ring"),
    ("ring2", "hollow_moon_ring"),
];
const CLASSES: [Loadout; 4] = [KNIGHT, REAPER, PYRO, ARCHER];

/// Skills that move the hero. The simulated players steer by walking.
const SKIP: [&str; 6] = [
    "kite_guarded_advance",
    "life_charge",
    "shoes_blink",
    "lboots_dash",
    "mboots_run_away",
    "pboots_charge",
];

#[derive(Debug, Clone, Copy)]
struct Outcome {
    won: bool,
    seconds: f64,
    boss_left: f64,
    alive: usize,
}

struct Fight<'a> {
    species: &'a str,
    row: &'a RosterRow,
    health: i32,
    gear_tier: i32,
    team: &'a [Loadout],
    seed: u64,
}

fn shipped_roster() -> Roster {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    Roster::load(roster::default_path(&root.join("data"))).unwrap()
}

fn arm(sim: &mut Sim, species: &str, row: &RosterRow, health: i32) {
    let catalogs = sim.catalogs.clone();
    let base = catalogs.combat.monster(species).unwrap();
    let mut definition = roster::derive(
        base,
        health,
        &row.gear,
        &catalogs.monsters,
        &catalogs.items,
        catalogs.combat.abilities(),
    )
    .unwrap();
    roster::add_boss_rules(&mut definition, row);
    let combat: CombatCatalog = catalogs.combat.with_monster(definition);
    sim.catalogs = Arc::new(Catalogs {
        combat: Arc::new(combat),
        items: catalogs.items.clone(),
        monsters: catalogs.monsters.clone(),
        quests: catalogs.quests.clone(),
    });
}

fn join(sim: &mut Sim, engine: &mut Engine, id: i64, region: &str, gear: &Loadout, tier: i32, at: Point) {
    let mut bag = Bag::default();
    for (index, (slot, key)) in gear.iter().enumerate() {
        let uid = id * 100 + index as i64;
        bag.serial = bag.serial.max(uid);
        bag.slots.insert(
            slot.to_string(),
            BagItem {
                uid,
                key: key.to_string(),
                tier,
                count: 1,
                definition: sim.catalogs.items.gear_tier(key, tier).unwrap().id,
                instance_id: None,
                crafted_by: None,
            },
        );
    }
    let inventory = Inventory::new(id, bag);
    let mut hero = Hero::new(id, &inventory, &sim.catalogs.items);
    hero.unit.hp = i32::MAX / 2;
    sim.heroes.insert(id, hero);
    sim.inventories.insert(id, inventory);
    let conn = ConnId(id as u64);
    sim.sessions.insert(
        conn,
        Session::new(conn, id, format!("u{id}"), id, format!("Hero {id}"), region.to_string(), 0),
    );
    let _ = sim.world.spawn(id, region);
    sim.world.place_for_test(id, at);
    engine.enqueue(Event::Combat(CombatEvent::HeroSync { actor: id }));
}

fn ring(sim: &Sim, region: &str, center: Point, meters: f64, angle: f64) -> Option<Point> {
    let map = sim.world.map(region)?;
    let point = Point::new(
        center.x + (angle.cos() * meters * 1000.0) as i32,
        center.y + (angle.sin() * meters * 1000.0) as i32,
        center.height,
    );
    let cell = map.nearest(point, 1500, 1500);
    (cell >= 0).then(|| map.point(cell))
}

fn meters(a: Point, b: Point) -> f64 {
    f64::from(a.x - b.x).hypot(f64::from(a.y - b.y)) / 1000.0
}

/// When the current area attack started, how far it reaches, or `None`.
fn danger(sim: &Sim, species: &str) -> Option<(u64, f64)> {
    let boss = sim.combat.actor(BOSS)?;
    let definition = sim.catalogs.combat.monster(species)?;
    if raid::DragonRaid::handles(species) {
        let cast = sim.combat.raid.casts.get(&BOSS)?;
        return (cast.impact > sim.tick && matches!(cast.key.as_str(), "cataclysm" | "wingstorm" | "nullfire"))
            .then_some((cast.start, cast.reach));
    }
    let action = boss.action.as_ref()?;
    if action.resolved || action.interrupted || action.resolve_tick <= sim.tick {
        return None;
    }
    if boss.nova_active() {
        return Some((action.started_tick, f64::from(definition.nova_radius) + definition.radius));
    }
    (!definition.area_event.is_empty()).then_some((action.started_tick, definition.reach + definition.radius))
}

fn act(sim: &mut Sim, engine: &mut Engine, id: i64, species: &str, region: &str, fled: &mut BTreeMap<i64, bool>) {
    let conn = ConnId(id as u64);
    let Some(hero) = sim.combat.actor(id).cloned() else {
        return;
    };
    let (Some(me), Some(boss)) = (
        monsters::live_position(&sim.world, &hero),
        sim.combat.actor(BOSS).and_then(|boss| monsters::live_position(&sim.world, boss)),
    ) else {
        return;
    };
    let definition = sim.catalogs.combat.monster(species).unwrap().clone();
    let gap = meters(me, boss);
    let range = hero
        .abilities
        .get(&0)
        .and_then(|key| sim.catalogs.combat.ability(key))
        .map_or(2.0, |ability| f64::from(ability.trigger_range));
    let ranged = range > 4.0;
    let away = f64::from(me.y - boss.y).atan2(f64::from(me.x - boss.x));
    let sequence = 1;

    // Leave an area attack, and stay out until it lands.
    let threat = danger(sim, species).filter(|(started, _)| sim.tick >= started + REACTION);
    let flee = match threat {
        Some((_, reach)) if gap < reach + 1.0 => Some(reach + 2.0),
        Some(_) => return,
        // A ranged hero keeps away from a boss that must walk to its target.
        None if ranged
            && definition.reach + 1.0 < range
            && sim.combat.actor(BOSS).and_then(|boss| boss.target) == Some(id)
            && gap < definition.reach + definition.radius + 1.2 =>
        {
            Some(range - 0.5)
        }
        None => None,
    };
    if let Some(distance) = flee {
        // Circle around the boss's home so the leash never breaks.
        let home = sim.combat.actor(BOSS).and_then(|boss| boss.home).unwrap_or(boss);
        let best = (-6..=6_i32)
            .filter_map(|step| ring(sim, region, boss, distance, away + f64::from(step) * 0.3).map(|point| (step, point)))
            .filter(|(_, point)| meters(*point, boss) > gap.min(distance - 1.0) && meters(*point, home) < 18.0)
            .min_by_key(|(step, point)| step.abs() * 500 + meters(*point, home) as i32 * 100);
        if let Some((_, point)) = best {
            fled.insert(id, true);
            engine.enqueue(Event::Movement(MovementEvent::MoveRequested {
                id,
                destination: WorldPosition::new(point.x, point.y),
                tick: sim.tick as i64,
            }));
            return;
        }
    }
    let attack = Event::Combat(CombatEvent::AttackTargetRequested {
        conn,
        sequence,
        target: BOSS as i32,
    });
    if hero.target != Some(BOSS) || fled.insert(id, false) == Some(true) {
        engine.enqueue(attack);
        return;
    }
    if hero.action.is_some() || sim.tick < hero.gcd_until || hero.pending_skill.is_some() {
        return;
    }
    for (slot, key) in &hero.abilities {
        if *slot == 0 || SKIP.iter().any(|skip| key.starts_with(skip)) {
            continue;
        }
        let ready = hero
            .item_uids
            .get(slot)
            .and_then(|uid| hero.item_cooldowns.get(uid))
            .is_none_or(|until| *until <= sim.tick);
        let Some(ability) = sim.catalogs.combat.ability(key) else {
            continue;
        };
        // A ranged hero does not run into melee for a shield slam.
        if ready && (ability.trigger_range == 0 || gap <= f64::from(ability.trigger_range).max(range) && !(ranged && ability.trigger_range < 5)) {
            engine.enqueue(Event::Combat(CombatEvent::UseGearSkillRequested {
                conn,
                sequence,
                slot: *slot,
                dx: 0,
                dz: 0,
                target: None,
            }));
            return;
        }
    }
    // Each request buys one basic attack; the game client keeps asking.
    if sim.tick >= hero.next_attack {
        engine.enqueue(attack);
    }
}

fn boss_home(sim: &Sim, species: &str, region: &str) -> Point {
    let map = sim.world.map(region).unwrap();
    let sites = sim
        .catalogs
        .monsters
        .sites_for(&format!("{region}/{species}"))
        .or_else(|| sim.catalogs.monsters.sites_for(species));
    let center = sim
        .catalogs
        .monsters
        .groups_for(region)
        .and_then(|groups| groups.iter().find(|group| group.species == species))
        .and_then(|group| group.center);
    let (x, z) = match (sites.and_then(|sites| sites.first()), center) {
        (Some(site), _) => (site[0], site[1]),
        (None, Some(center)) => (center[0], center[2]),
        _ => panic!("{species} has no home in {region}"),
    };
    let point = Point::new((x * 1000.0) as i32, (z * 1000.0) as i32, 0);
    let cell = map.nearest(point, 5000, 100_000);
    assert!(cell >= 0, "{species} home is not walkable");
    map.point(cell)
}

fn fight(setup: &Fight<'_>) -> Outcome {
    let region = setup.row.map.as_str();
    let species = setup.species;
    let mut sim = sim_with_regions(&[region]);
    // Region monsters appear on tick zero; start later so only the boss does.
    sim.tick = 1000 + setup.seed * 7;
    arm(&mut sim, species, setup.row, setup.health);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    let home = boss_home(&sim, species, region);
    engine.enqueue(Event::Combat(CombatEvent::MonsterSpawn {
        actor: BOSS,
        species: species.to_string(),
        region: region.to_string(),
        point: home,
        aggro: 10.0,
        leash: 22.0,
        wander: 0.0,
        arena_match: None,
    }));
    let size = setup.team.len();
    for (index, gear) in setup.team.iter().enumerate() {
        let angle = setup.seed as f64 * 1.3 + index as f64 * 6.283 / size as f64;
        let at = (0..12)
            .find_map(|turn| ring(&sim, region, home, 9.0, angle + f64::from(turn) * 0.5))
            .unwrap_or(home);
        join(&mut sim, &mut engine, index as i64 + 1, region, gear, setup.gear_tier, at);
    }
    let mut inboxes = Vec::new();
    for id in 1..=size as u64 {
        let (out, inbox) = tokio::sync::mpsc::unbounded_channel();
        sim.registry.register(ConnId(id), out);
        inboxes.push(inbox);
    }
    let start = sim.tick;
    let mut fled = BTreeMap::new();
    let mut outcome = Outcome { won: false, seconds: 0.0, boss_left: 1.0, alive: 0 };
    drain(&mut sim, &mut engine, start);
    while sim.tick < start + TIME_LIMIT {
        sim.now_ms += 10;
        let tick = sim.tick;
        engine.enqueue(Event::Tick(TickEvent::Tick { tick }));
        engine.drain(tick, &mut |event| dispatch(&mut sim, event));
        sim.tick += 1;
        if !sim.tick.is_multiple_of(10) {
            continue;
        }
        for inbox in &mut inboxes {
            while inbox.try_recv().is_ok() {}
        }
        let mut alive = 0;
        for id in 1..=size as i64 {
            let Some(hero) = sim.combat.actor_mut(id) else {
                continue;
            };
            if hero.dead || hero.hp <= 0 {
                hero.revive_at = u64::MAX;
                continue;
            }
            alive += 1;
            act(&mut sim, &mut engine, id, species, region, &mut fled);
        }
        let boss = sim.combat.actor(BOSS).filter(|boss| !boss.dead && boss.hp > 0);
        outcome = Outcome {
            won: boss.is_none(),
            seconds: (sim.tick - start) as f64 / 100.0,
            boss_left: boss.map_or(0.0, |boss| f64::from(boss.hp) / f64::from(boss.original_max_hp)),
            alive,
        };
        if boss.is_none() || alive == 0 {
            break;
        }
    }
    outcome
}

/// Team line-ups tried for each size. The best result counts.
fn teams(size: usize) -> Vec<Vec<Loadout>> {
    if size == 1 {
        return CLASSES.iter().map(|class| vec![*class]).collect();
    }
    [
        [KNIGHT, PYRO, ARCHER, REAPER],
        [KNIGHT, REAPER, PYRO, PYRO],
        [PYRO, ARCHER, PYRO, ARCHER],
        [REAPER, REAPER, KNIGHT, REAPER],
    ]
    .iter()
    .map(|order| (0..size).map(|index| order[index % 4]).collect())
    .collect()
}

/// Limit a run to some bosses with `BOSS=kharoz,veyl`.
fn chosen(species: &str) -> bool {
    std::env::var("BOSS").map_or(true, |only| only.split(',').any(|name| name == species))
}

/// Wins per health step, for picking a boss's health. Choose the bosses with
/// `BOSS=kharoz,veyl` and the health values with `STEPS=9000,10000`.
#[test]
#[ignore = "tuning tool; prints a table"]
fn boss_balance_grid() {
    let roster = shipped_roster();
    let steps: Vec<i32> = std::env::var("STEPS")
        .unwrap_or("4000,6000,8000,10000,12000,14000,17000,20000,24000,28000,34000".into())
        .split(',').map(|step| step.parse().unwrap()).collect();
    let mut jobs = Vec::new();
    for (species, row) in roster.monsters() {
        if row.rank != Rank::Boss || species == raid::BOSS || !chosen(species) {
            continue;
        }
        for (bonus, size) in [(0, 3), (1, 2), (2, 1), (0, 4), (1, 3), (2, 2)] {
            if row.tier + bonus > 6 { continue; }
            for health in &steps {
                for team in 0..teams(size).len() {
                    for seed in 0..3 {
                        jobs.push((species, row, bonus, size, *health, team, seed));
                    }
                }
            }
        }
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    let results = std::sync::Mutex::new(BTreeMap::new());
    std::thread::scope(|scope| {
        for _ in 0..12 {
            scope.spawn(|| {
                while let Some((species, row, bonus, size, health, team, seed)) = jobs.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)) {
                    let line = &teams(*size)[*team];
                    let end = fight(&Fight { species, row, health: *health, gear_tier: row.tier + bonus, team: line, seed: *seed });
                    *results.lock().unwrap().entry((species.as_str(), *size as i32 + *bonus < 4, *bonus, *size)).or_insert_with(BTreeMap::new)
                        .entry(*health).or_insert_with(BTreeMap::new).entry(*team).or_insert(0) += i32::from(end.won);
                }
            });
        }
    });
    println!("GRID {steps:?} wins of 3 per line-up");
    for ((species, fail, bonus, size), cells) in results.into_inner().unwrap() {
        let text: Vec<String> = cells.values().map(|teams| teams.values().map(|wins| wins.to_string()).collect()).collect();
        println!("GRID {species:14} {} {size}p+{bonus} {}", if fail { "FAIL" } else { "WIN " }, text.join(" "));
    }
}


/// Check the shipped boss health: too small a team loses, the intended one
/// can win. Ignored by default because the dashboard may change the roster.
#[test]
#[ignore = "slow; run after changing boss health or gear"]
fn boss_balance_table() {
    const SEEDS: u64 = 6;
    let roster = shipped_roster();
    let mut jobs = Vec::new();
    for (species, row) in roster.monsters() {
        if row.rank != Rank::Boss || !chosen(species) {
            continue;
        }
        let dragon = species == raid::BOSS;
        let sizes: &[usize] = if dragon { &[5, 10] } else { &[1, 2, 3, 4] };
        for bonus in 0..=(6 - row.tier).min(2) {
            for size in sizes {
                for team in 0..teams(*size).len() {
                    for seed in 10..10 + if dragon { 2 } else { SEEDS } {
                        jobs.push((species, row, bonus, *size, team, seed));
                    }
                }
            }
        }
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    let results = std::sync::Mutex::new(BTreeMap::new());
    std::thread::scope(|scope| {
        for _ in 0..12 {
            scope.spawn(|| {
                while let Some((species, row, bonus, size, team, seed)) =
                    jobs.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed))
                {
                    let end = fight(&Fight {
                        species,
                        row,
                        health: row.health,
                        gear_tier: row.tier + bonus,
                        team: &teams(*size)[*team],
                        seed: *seed,
                    });
                    results
                        .lock()
                        .unwrap()
                        .entry((species.as_str(), *bonus, *size))
                        .or_insert_with(BTreeMap::new)
                        .entry(*team)
                        .or_insert_with(Vec::new)
                        .push(end);
                }
            });
        }
    });
    let mut problems = Vec::new();
    for ((species, bonus, size), lines) in results.into_inner().unwrap() {
        let runs: usize = lines.values().map(Vec::len).sum();
        let wins: Vec<usize> = lines
            .values()
            .map(|runs| runs.iter().filter(|run| run.won).count())
            .collect();
        let total: usize = wins.iter().sum();
        let (seconds, left) = lines.values().flatten().fold((0.0, 0.0), |sum, run| {
            (sum.0 + run.seconds / runs as f64, sum.1 + run.boss_left / runs as f64)
        });
        println!(
            "TABLE {species:14} gear +{bonus} {size:2} players: {total:2}/{runs} wins {wins:?} {seconds:.0}s, boss left {:.0}%",
            left * 100.0
        );
        if species == raid::BOSS {
            // The last tenth needs ten living attackers. Fallen heroes do not
            // come back here, so reaching that ward counts as holding on.
            let reached = lines.values().flatten().filter(|run| run.boss_left < 0.101).count();
            println!("TABLE {species:14} {size:2} players reached the ward in {reached}/{runs}");
            if (size >= raid::RAID_SIZE) != (reached * 2 >= runs) || size < raid::RAID_SIZE && total > 0 {
                problems.push(format!("{species}: {size} players reached the ward {reached}/{runs}"));
            }
            continue;
        }
        // Health is the only dial, so the limits are uneven on purpose. A solo
        // win is never fine and a team one short rarely wins. Item stats grow
        // too little per tier to promise a win to two players at +2.
        let needed = 4 - bonus as usize;
        let best = wins.iter().max().copied().unwrap_or(0);
        if size == 1 && total > 0 || size < needed && total * 4 > runs {
            problems.push(format!("{species}: {size} players at +{bonus} won {total}/{runs}"));
        }
        if size == needed && bonus < 2 && best * 2 < runs / lines.len() {
            problems.push(format!("{species}: {size} players at +{bonus} rarely win"));
        }
    }
    assert!(problems.is_empty(), "{problems:#?}");
}

#[test]
fn bosses_grow_furious() {
    let roster = shipped_roster();
    let row = roster.row("kharoz").unwrap();
    let mut sim = sim_with_regions(&["desert"]);
    sim.tick = 1000;
    arm(&mut sim, "kharoz", row, 5000);
    let definition = sim.catalogs.combat.monster("kharoz").unwrap().clone();
    let mut boss = crate::game::combat::state::actor::Combatant::from_monster(BOSS, &definition, None);
    super::monster_turn::set_timer(&mut boss, "fury", 1000);
    sim.combat.actors.insert(BOSS, boss);
    let calm_ticks = definition.fury_after_ms as u64 / 10;
    sim.tick = 1000 + calm_ticks;
    assert_eq!(super::monster_turn::fury(&sim, BOSS), 0);
    sim.tick += 1000;
    assert_eq!(super::monster_turn::fury(&sim, BOSS), 10 * definition.fury_percent);
    super::monster_turn::calm(sim.combat.actor_mut(BOSS).unwrap());
    assert_eq!(super::monster_turn::fury(&sim, BOSS), 0);
}
