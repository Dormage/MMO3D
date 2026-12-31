//! What worn gear does to the normal attack, from the bag to the health bar.

use std::sync::Arc;

use super::tests::sim;
use crate::events::{CombatEvent, Engine, Event, InventoryEvent, Metrics};
use crate::game::combat::state::actor::Combatant;
use crate::game::models::combat::Hero;
use crate::game::models::inventory::{Bag, BagItem, Inventory};
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

const ATTACKER: i64 = 1;
const TARGET: i64 = 2;
const WEAPONS: [&str; 15] = [
    "arming_sword",
    "katana",
    "longsword",
    "scimitar",
    "flail",
    "mace",
    "waraxe",
    "trident",
    "scythe",
    "long_spear",
    "curse_staff",
    "loop_staff",
    "s_staff",
    "great_bow",
    "recurve_bow",
];
/// Every piece that raises attack.
const ATTACK_GEAR: [(&str, &str); 7] = [
    ("helmet", "leather_helmet"),
    ("chest", "leather_tunic"),
    ("legs", "leather_pants"),
    ("neck", "stormglass_amulet"),
    ("ring", "ashen_oath_ring"),
    ("ring2", "hollow_moon_ring"),
    ("off_hand", "aspis"),
];

fn bag(gear: &[(&str, &str)], tier: i32) -> Bag {
    let mut bag = Bag::default();
    for (index, (slot, key)) in gear.iter().enumerate() {
        bag.slots.insert(
            slot.to_string(),
            BagItem {
                uid: index as i64 + 1,
                key: key.to_string(),
                tier,
                count: 1,
                definition: 0,
                instance_id: None,
                crafted_by: None,
            },
        );
    }
    bag
}

/// Damage of one normal attack on a dummy. The gear goes on while
/// the hero is already in the world, like in the inventory window.
fn normal_attack(sim: &mut Sim, gear: &[(&str, &str)], tier: i32) -> i32 {
    sim.combat.remove_actor(ATTACKER);
    sim.combat.remove_actor(TARGET);
    sim.tick = 0;
    let empty = Inventory::new(ATTACKER, Bag::default());
    sim.heroes
        .insert(ATTACKER, Hero::new(ATTACKER, &empty, &sim.catalogs.items));
    sim.inventories.insert(ATTACKER, empty);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::HeroSync { actor: ATTACKER }));
    super::tests::drain(sim, &mut engine, 0);

    sim.inventories
        .insert(ATTACKER, Inventory::new(ATTACKER, bag(gear, tier)));
    engine.enqueue(Event::Inventory(InventoryEvent::EquipmentChanged {
        id: ATTACKER,
    }));
    super::tests::drain(sim, &mut engine, 0);

    // As much defense as a hero without gear.
    sim.combat.insert_actor(Combatant::new_monster(
        TARGET,
        "dummy",
        "Dummy",
        100_000,
        0.4,
        Some(Point::new(1000, 0, 0)),
        10,
        10,
        10,
        0,
    ));
    let hero = sim.combat.actor_mut(ATTACKER).unwrap();
    hero.point = Some(Point::new(0, 0, 0));
    hero.safe = false;
    hero.hp = 500;
    engine.enqueue(Event::Combat(CombatEvent::TargetRequested {
        conn: None,
        sequence: 0,
        actor: ATTACKER,
        target: TARGET,
        action_id: None,
    }));
    // The curse staff only hurts over time.
    let until = if gear[0].1 == "curse_staff" { 600 } else { 120 };
    for tick in 0..=until {
        sim.tick = tick;
        super::tests::drain(sim, &mut engine, tick);
    }
    100_000 - sim.combat.actor(TARGET).unwrap().hp
}

#[test]
fn attack_gear_raises_every_normal_attack() {
    let mut sim = sim();
    for weapon in WEAPONS {
        for tier in [1, 6] {
            let bare = normal_attack(&mut sim, &[("main_hand", weapon)], tier);
            let mut gear = vec![("main_hand", weapon)];
            gear.extend(ATTACK_GEAR);
            let full = normal_attack(&mut sim, &gear, tier);
            println!("{weapon} T{tier}: weapon only {bare}, full attack gear {full}");
            assert!(full > bare, "{weapon} T{tier}: {full} is not above {bare}");
            assert!(bare > 0, "{weapon} T{tier} does no damage");
        }
    }
}

/// Attack and defense after the ring went on in the world.
fn with_ring(sim: &mut Sim, ring: &str) -> (i32, i32) {
    normal_attack(sim, &[("main_hand", "longsword"), ("ring", ring)], 6);
    let hero = sim.combat.actor(ATTACKER).unwrap();
    assert!(!hero.effects.entries().is_empty());
    (hero.attack_power(), hero.defense())
}

#[test]
fn percentages_from_rings_survive_effects() {
    let mut sim = sim();
    let (attack, defense) = with_ring(&mut sim, "mossbound_ring");
    assert_eq!((attack, defense), (130, 10));
    // 13 percent more, rounded.
    assert_eq!(with_ring(&mut sim, "hollow_moon_ring"), (147, 10));
    assert_eq!(with_ring(&mut sim, "thornsignet_ring"), (130, 11));
}

/// An edit in the dashboard counts at once for a hero who already wears the
/// item, and a stat the item never had works too.
#[test]
fn editing_an_item_changes_the_fight_of_its_wearer() {
    let mut sim = sim();
    let directory = tempfile::tempdir().unwrap();
    let data = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../data");
    for name in ["equipment.json", "item_rules.json"] {
        std::fs::copy(data.join(name), directory.path().join(name)).unwrap();
    }
    let items = crate::content::items::ItemCatalog::load(
        data.join("../backend_v2/data/inventory.json"),
        data.join("crafting.json"),
        directory.path().join("equipment.json"),
    )
    .unwrap();
    sim.catalogs = Arc::new(crate::content::Catalogs {
        items: Arc::new(items),
        combat: sim.catalogs.combat.clone(),
        monsters: sim.catalogs.monsters.clone(),
        quests: sim.catalogs.quests.clone(),
    });
    let before = normal_attack(&mut sim, &[("main_hand", "longsword")], 6);
    let max = sim.combat.actor(ATTACKER).unwrap().max_hp();

    let (reply, mut answer) = tokio::sync::oneshot::channel();
    let draft = serde_json::json!({"name": "Longsword", "attack": "auto_attack_longsword_t6",
        "skill": "execute_t6", "stats": {"attack_power": 600, "max_hp": 5000, "lifesteal": 50}});
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Admin(crate::events::AdminEvent::EditGear {
        key: "longsword".to_string(),
        tier: 6,
        draft: serde_json::from_value(draft).unwrap(),
        reply,
    }));
    let tick = sim.tick;
    super::tests::drain(&mut sim, &mut engine, tick);
    assert!(answer.try_recv().unwrap().is_ok());
    // Still the same hero with the same sword on.
    let hero = sim.combat.actor(ATTACKER).unwrap();
    assert_eq!(hero.max_hp(), max + 5000);
    assert_eq!(hero.attack_power(), 610);

    let target = |sim: &Sim| sim.combat.actor(TARGET).unwrap().hp;
    let full = target(&sim);
    sim.combat.actor_mut(ATTACKER).unwrap().hp = 100;
    engine.enqueue(Event::Combat(CombatEvent::TargetRequested {
        conn: None,
        sequence: 0,
        actor: ATTACKER,
        target: TARGET,
        action_id: None,
    }));
    for tick in tick + 1..tick + 200 {
        sim.tick = tick;
        super::tests::drain(&mut sim, &mut engine, tick);
    }
    let dealt = full - target(&sim);
    assert!(dealt > 2 * before, "{dealt} after {before}");
    // Half of it came back, give or take rounding and regeneration.
    let healed = sim.combat.actor(ATTACKER).unwrap().hp - 100;
    assert!((healed - dealt / 2).abs() <= 10, "{healed} of {dealt}");
}

fn stat(sim: &Sim, item: &str, tier: i32, stat: &str) -> i64 {
    let row = sim.catalogs.items.gear_tier(item, tier).unwrap();
    row.stat(stat).unwrap_or(0).into()
}

/// The shipped numbers keep the idea of docs/item-balance.md: heavier armor
/// has more health and defense, lighter armor more speed, and slow weapons
/// more attack than fast ones.
#[test]
fn armor_and_weapons_keep_their_character() {
    let sim = sim();
    let sets = [
        ["cloth_hood", "cloth_robe", "cloth_pants", "cloth_shoes"],
        [
            "leather_helmet",
            "leather_tunic",
            "leather_pants",
            "leather_boots",
        ],
        ["mail_coif", "mail_hauberk", "mail_leggings", "mail_boots"],
        [
            "plate_helmet",
            "plate_chestplate",
            "plate_leggings",
            "plate_boots",
        ],
    ];
    let mut before = 0;
    for tier in 1..=6 {
        let total = |set: usize, keys: &[&str]| -> i64 {
            sets[set]
                .iter()
                .flat_map(|item| keys.iter().map(|key| stat(&sim, item, tier, key)))
                .sum()
        };
        let speed = ["combat_speed_percent", "move_speed_percent"];
        for set in 1..4 {
            assert!(total(set, &["max_hp"]) > total(set - 1, &["max_hp"]));
            assert!(total(set, &["defense"]) > total(set - 1, &["defense"]));
        }
        assert!(total(0, &speed) > total(2, &speed) && total(1, &speed) > total(2, &speed));
        assert!(total(2, &speed) > total(3, &speed));
        assert!(total(0, &["max_hp"]) > before, "tier {tier}");
        before = total(0, &["max_hp"]);
        let attack = |weapon| stat(&sim, weapon, tier, "attack_power");
        assert!(attack("waraxe") > attack("longsword"));
        assert!(attack("longsword") > attack("katana"));
        assert!(attack("great_bow") > attack("recurve_bow"));
        let pace = |weapon| stat(&sim, weapon, tier, "combat_speed");
        assert!(pace("recurve_bow") > pace("longsword") && pace("longsword") > pace("great_bow"));
    }
}

/// The bow's own speed counts first, then the boosts multiply it.
#[test]
fn boosts_multiply_the_speed_of_the_weapon() {
    let mut sim = sim();
    normal_attack(
        &mut sim,
        &[("main_hand", "recurve_bow"), ("ring", "embercoil_ring")],
        6,
    );
    let (flat, boost) = (
        stat(&sim, "recurve_bow", 6, "combat_speed"),
        stat(&sim, "recurve_bow", 6, "combat_speed_percent")
            + stat(&sim, "embercoil_ring", 6, "combat_speed_percent"),
    );
    let speed = (100 + flat) * (100 + boost) / 100;
    assert!(flat > 0 && boost > 0 && speed > 100 + flat + boost);
    let hero = sim.combat.actor(ATTACKER).unwrap();
    assert_eq!(
        i64::from(
            hero.stats
                .get_base(crate::game::combat::core::stats::Stat::CombatSpeed)
        ),
        speed
    );
}

/// Damage per second of normal attacks for every weapon. For balancing:
/// `cargo test --lib weapon_table -- --ignored --nocapture`
#[test]
#[ignore = "prints numbers for balancing"]
fn weapon_table() {
    use crate::game::combat::core::stats::Stat;
    let mut sim = sim();
    for weapon in WEAPONS {
        for tier in [1, 3, 6] {
            for (attack, speed) in [(0, 0), (100, 0), (100, 30), (100, -20)] {
                normal_attack(&mut sim, &[("main_hand", weapon)], tier);
                let actor = sim.combat.actor_mut(ATTACKER).unwrap();
                actor.stats.set_base(Stat::AttackPower, attack);
                actor.stats.set_base(Stat::SkillPower, 0);
                actor.stats.set_base(Stat::CombatSpeed, 100 + speed);
                sim.combat
                    .actor_mut(TARGET)
                    .unwrap()
                    .stats
                    .set_base(Stat::Defense, 0);
                // Nothing from the warm-up has a timer in the new engine.
                sim.combat.actor_mut(TARGET).unwrap().effects = Default::default();
                sim.combat.actor_mut(ATTACKER).unwrap().action = None;
                let mut engine = Engine::new(Arc::new(Metrics::disabled()));
                engine.enqueue(Event::Combat(CombatEvent::TargetRequested {
                    conn: None,
                    sequence: 0,
                    actor: ATTACKER,
                    target: TARGET,
                    action_id: None,
                }));
                let (start, hp) = (sim.tick, sim.combat.actor(TARGET).unwrap().hp);
                for tick in start + 1..=start + 3000 {
                    sim.tick = tick;
                    super::tests::drain(&mut sim, &mut engine, tick);
                }
                let dealt = hp - sim.combat.actor(TARGET).unwrap().hp;
                println!("DPS {weapon} {tier} {attack} {speed} {}", dealt / 30);
            }
        }
    }
}

/// Seconds of normal attacks each build needs to kill each other build, with
/// the shipped items. For balancing:
/// `cargo test --lib build_table -- --ignored --nocapture`
#[test]
#[ignore = "prints numbers for balancing"]
fn build_table() {
    use crate::game::combat::core::stats::Stat;
    let armor = |set: &str| match set {
        "cloth" => ["cloth_hood", "cloth_robe", "cloth_pants", "cloth_shoes"],
        "leather" => [
            "leather_helmet",
            "leather_tunic",
            "leather_pants",
            "leather_boots",
        ],
        "mail" => ["mail_coif", "mail_hauberk", "mail_leggings", "mail_boots"],
        _ => [
            "plate_helmet",
            "plate_chestplate",
            "plate_leggings",
            "plate_boots",
        ],
    };
    let extras = |set: &str| match set {
        "cloth" => [
            "round_shield",
            "sunward_amulet",
            "embercoil_ring",
            "brookglass_ring",
        ],
        "leather" => [
            "aspis",
            "stormglass_amulet",
            "hollow_moon_ring",
            "ashen_oath_ring",
        ],
        "mail" => [
            "kite_shield",
            "nullstone_amulet",
            "ashen_oath_ring",
            "ironroot_ring",
        ],
        _ => [
            "tower_shield",
            "nullstone_amulet",
            "ironroot_ring",
            "thornsignet_ring",
        ],
    };
    let sets = ["cloth", "leather", "mail", "plate"];
    let mut sim = sim();
    let mut stats = std::collections::HashMap::new();
    for pass in 0..2 {
        for weapon in WEAPONS {
            for set in sets {
                for tier in [1, 3, 6] {
                    let [helmet, chest, legs, boots] = armor(set);
                    let [off_hand, neck, ring, ring2] = extras(set);
                    let gear = [
                        ("main_hand", weapon),
                        ("off_hand", off_hand),
                        ("helmet", helmet),
                        ("chest", chest),
                        ("legs", legs),
                        ("boots", boots),
                        ("neck", neck),
                        ("ring", ring),
                        ("ring2", ring2),
                    ];
                    for foe in sets {
                        for foe_tier in [1, 3, 6] {
                            if pass == 0 && (foe, foe_tier) != ("cloth", 1)
                                || pass == 1 && tier != foe_tier && (set, foe) != ("mail", "mail")
                            {
                                continue;
                            }
                            normal_attack(&mut sim, &gear, tier);
                            let actor = sim.combat.actor(ATTACKER).unwrap();
                            let own = [
                                actor.max_hp(),
                                actor.defense(),
                                actor.attack_power(),
                                actor.skill_power(),
                                actor.combat_speed(),
                                actor.move_speed(),
                                actor.cooldown_reduction(),
                            ];
                            if pass == 0 {
                                println!("BUILD {weapon} {set} {tier} {own:?}");
                                stats.insert((set, tier), own);
                                continue;
                            }
                            let [hp, defense, ..] = stats[&(foe, foe_tier)];
                            sim.combat.remove_actor(TARGET);
                            sim.combat.insert_actor(Combatant::new_monster(
                                TARGET,
                                "dummy",
                                "Dummy",
                                hp,
                                0.4,
                                Some(Point::new(1000, 0, 0)),
                                10,
                                defense,
                                10,
                                0,
                            ));
                            let dummy = sim.combat.actor_mut(TARGET).unwrap();
                            dummy.stats.set_base(Stat::Defense, defense);
                            let hero = sim.combat.actor_mut(ATTACKER).unwrap();
                            hero.next_attack = 0;
                            hero.gcd_until = 0;
                            hero.action = None;
                            let start = sim.tick;
                            let mut engine = Engine::new(Arc::new(Metrics::disabled()));
                            engine.enqueue(Event::Combat(CombatEvent::TargetRequested {
                                conn: None,
                                sequence: 0,
                                actor: ATTACKER,
                                target: TARGET,
                                action_id: None,
                            }));
                            while sim.tick < start + 20_000
                                && sim.combat.actor(TARGET).is_some_and(|foe| foe.hp > 0)
                            {
                                sim.tick += 1;
                                let tick = sim.tick;
                                super::tests::drain(&mut sim, &mut engine, tick);
                            }
                            println!(
                                "KILL {weapon} {set} {tier} {foe} {foe_tier} {}",
                                (sim.tick - start) as f64 / 100.0
                            );
                        }
                    }
                }
            }
        }
    }
}
