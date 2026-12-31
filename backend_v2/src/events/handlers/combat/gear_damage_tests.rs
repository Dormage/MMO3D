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
    let weapons = [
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
    for weapon in weapons {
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
    assert_eq!((attack, defense), (20, 10));
    // 13 percent more, rounded.
    assert_eq!(with_ring(&mut sim, "hollow_moon_ring"), (23, 10));
    assert_eq!(with_ring(&mut sim, "thornsignet_ring"), (20, 11));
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
        "skill": "execute_t6", "stats": {"attack_power": 200, "max_hp": 5000, "lifesteal": 50}});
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
    assert_eq!(hero.attack_power(), 210);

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
